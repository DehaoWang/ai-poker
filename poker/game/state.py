"""游戏状态与规则引擎"""

from poker.cards.deck import Deck
from poker.game.constants import ActionType, Street


class TexasHoldemEnv:
    def __init__(self, players, evaluator, small_blind=1, big_blind=2, starting_stack=200):
        self.players = players
        self.num_players = len(players)
        self.sb_amount = small_blind
        self.bb_amount = big_blind
        self.starting_stack = starting_stack
        self.evaluator = evaluator

        self.button_idx = -1
        self.sb_idx = -1
        self.bb_idx = -1

        self.last_pot = 0
        self.last_winners = []

    def reset_tournament(self):
        for p in self.players:
            p.stack = self.starting_stack
        self.button_idx = -1
        return self.reset_hand()

    def _get_next_alive_idx(self, current_idx):
        """寻找锦标赛未破产玩家 (用于庄家、盲注位分配)"""
        idx = (current_idx + 1) % self.num_players
        while self.players[idx].stack <= 0:
            idx = (idx + 1) % self.num_players
        return idx

    def _get_next_acting_idx(self, current_idx):
        """寻找单局需要行动的玩家 (没破产、没弃牌、没全押)"""
        idx = (current_idx + 1) % self.num_players
        start_idx = idx
        while not (self.players[idx].is_active and not self.players[idx].is_all_in):
            idx = (idx + 1) % self.num_players
            if idx == start_idx:
                break
        return idx

    def reset_hand(self):
        self.last_pot = 0
        self.last_winners = []

        for p in self.players:
            p.reset_for_new_hand()

        alive_players = [p for p in self.players if p.stack > 0]
        if len(alive_players) <= 1:
            return None

        self.deck = Deck()
        self.community_cards = []
        self.main_pot = 0
        self.highest_bet = 0
        self.street = Street.PREFLOP

        self.button_idx = self._get_next_alive_idx(self.button_idx)
        self.sb_idx = self._get_next_alive_idx(self.button_idx)
        self.bb_idx = self._get_next_alive_idx(self.sb_idx)

        for p in self.players:
            if p.is_active:
                p.cards = self.deck.deal(2)

        self._force_bet(self.sb_idx, self.sb_amount)
        self._force_bet(self.bb_idx, self.bb_amount)
        self.players[self.sb_idx].has_acted_this_street = True
        self.players[self.bb_idx].has_acted_this_street = True

        self.highest_bet = self.bb_amount
        self.current_player_idx = self._get_next_acting_idx(self.bb_idx)

        return self._get_observation()

    def step(self, action_type, raise_amount=0):
        player = self.players[self.current_player_idx]

        if action_type == ActionType.FOLD:
            player.is_active = False
        elif action_type == ActionType.CHECK:
            if player.bet_this_street < self.highest_bet:
                raise ValueError("面临加注，不能 Check")
        elif action_type == ActionType.CALL:
            call_amount = int(self.highest_bet - player.bet_this_street)
            self.main_pot = int(self.main_pot + player.act_bet(call_amount))
        elif action_type in (ActionType.RAISE, ActionType.ALL_IN):
            amt = int(player.stack) if action_type == ActionType.ALL_IN else int(raise_amount)
            self.main_pot = int(self.main_pot + player.act_bet(amt))
            if player.bet_this_street > self.highest_bet:
                self.highest_bet = int(player.bet_this_street)

        player.has_acted_this_street = True

        self.current_player_idx = self._get_next_acting_idx(self.current_player_idx)

        active_players = [p for p in self.players if p.is_active]
        if len(active_players) <= 1:
            self._distribute_pot()
            self.street = Street.SHOWDOWN
            return self._get_observation(), 0, True

        active_not_all_in = [p for p in active_players if not p.is_all_in]
        if len(active_not_all_in) > 0:
            all_matched = all(p.bet_this_street == self.highest_bet for p in active_not_all_in)
            all_acted = all(p.has_acted_this_street for p in active_not_all_in)
            if all_matched and all_acted:
                self._advance_street()
        else:
            self._advance_street()

        return self._get_observation(), 0, self._is_done()

    def _advance_street_internal(self):
        if self.street == Street.PREFLOP:
            self.community_cards.extend(self.deck.deal(3))
            self.street = Street.FLOP
        elif self.street == Street.FLOP:
            self.community_cards.extend(self.deck.deal(1))
            self.street = Street.TURN
        elif self.street == Street.TURN:
            self.community_cards.extend(self.deck.deal(1))
            self.street = Street.RIVER

    def _advance_street(self):
        for p in self.players:
            p.bet_this_street = 0
            p.has_acted_this_street = False
        self.highest_bet = 0

        if self.street == Street.RIVER:
            self.street = Street.SHOWDOWN
            self._distribute_pot()
            return

        self._advance_street_internal()
        self.current_player_idx = self._get_next_acting_idx(self.button_idx)

        active_not_all_in = sum(1 for p in self.players if p.is_active and not p.is_all_in)
        while active_not_all_in <= 1 and self.street.value < Street.RIVER.value:
            self._advance_street_internal()
            active_not_all_in = sum(1 for p in self.players if p.is_active and not p.is_all_in)

    def _distribute_pot(self):
        """支持多人边池 (Side Pots) 的结算算法"""
        self.last_pot = self.main_pot
        self.last_winners = []
        self.main_pot = 0

        involved_players = [p for p in self.players if p.invested_this_hand > 0]
        if not involved_players:
            return

        while involved_players:
            min_investment = min(p.invested_this_hand for p in involved_players)
            min_investment = int(min_investment)
            current_pot = 0
            pot_contributors = []

            for p in involved_players:
                p.invested_this_hand = int(p.invested_this_hand - min_investment)
                current_pot = int(current_pot + min_investment)
                if p.is_active or p.is_all_in:
                    pot_contributors.append(p)

            if current_pot > 0 and pot_contributors:
                if len(pot_contributors) == 1:
                    winner = pot_contributors[0]
                    winner.stack = int(winner.stack + current_pot)
                    self.last_winners.append((winner.name, int(current_pot), "边池不战而胜"))
                else:
                    best_rank = 9999
                    winners = []
                    for p in pot_contributors:
                        full_hand = p.cards + self.community_cards
                        rank, hand_type = self.evaluator.evaluate_7_cards(full_hand)
                        if rank < best_rank:
                            best_rank = rank
                            winners = [(p, hand_type)]
                        elif rank == best_rank:
                            winners.append((p, hand_type))

                    share = int(current_pot) // len(winners)
                    remainder = int(current_pot) % len(winners)
                    for i, (w, hand_type) in enumerate(winners):
                        win_amount = int(share)
                        if i < remainder:
                            win_amount = int(win_amount + 1)
                        w.stack = int(w.stack + win_amount)
                        self.last_winners.append((w.name, int(win_amount), hand_type))

            involved_players = [p for p in involved_players if p.invested_this_hand > 0]

    def _force_bet(self, player_idx, amount):
        self.main_pot = int(self.main_pot + self.players[player_idx].act_bet(int(amount)))

    def _is_done(self):
        active_players = sum(1 for p in self.players if p.is_active)
        return active_players <= 1 or self.street == Street.SHOWDOWN

    def _get_observation(self):
        return {"pot": self.main_pot, "street": self.street, "community": self.community_cards}
