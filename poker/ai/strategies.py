"""AI策略库 - 多种策略实现"""

import random

from poker.ai.base import PokerStrategy
from poker.game.constants import ActionType


class SimpleStrategy(PokerStrategy):
    def __init__(self):
        super().__init__("简单策略")

    def get_action(self, game_state, valid_actions):
        if ActionType.RAISE not in valid_actions:
            return ActionType.CALL, 0
        r = random.random()
        if r < 0.1:
            return ActionType.FOLD, 0
        elif r < 0.8:
            return ActionType.CALL, 0
        else:
            return ActionType.RAISE, max(2, int(game_state["to_call"] * 2))


class ExploitativeStrategy(PokerStrategy):
    def __init__(self):
        super().__init__("剥削策略")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]
        player_idx = game_state["player_idx"]
        button_idx = game_state["button_idx"]
        num_players = game_state["num_players"]

        position_cat = self._get_position_category(player_idx, button_idx, num_players)
        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

        if not community_cards:
            return self._preflop(hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, hand_strength, valid_actions)
        else:
            return self._postflop(hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, hand_strength, valid_actions)

    def _preflop(self, hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, hand_strength, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)
        gap = ranks[0] - ranks[1]

        if to_call == 0:
            if hand_strength >= 0.7:
                raise_amount = self._calculate_raise_amount(to_call, pot_size, stack_size, bb_amount, "value")
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, raise_amount
            return ActionType.CALL, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1

            if hand_strength >= 0.75:
                if ActionType.RAISE in valid_actions and stack_size > to_call * 2:
                    raise_amount = min(int(to_call * 2.5), int(stack_size * 0.2))
                    return ActionType.RAISE, raise_amount
                return ActionType.CALL, 0

            if hand_strength >= 0.55 and pot_odds <= 0.25:
                return ActionType.CALL, 0

            if hand_strength >= 0.4 and pot_odds <= 0.15 and position_cat == "late":
                return ActionType.CALL, 0

            return ActionType.FOLD, 0

    def _postflop(self, hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, hand_strength, valid_actions):
        street = len(community_cards)
        bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

        if hand_strength >= 0.92:
            value_amount = self._calculate_raise_amount(to_call, pot_size, stack_size, 0, "value")
            if ActionType.RAISE in valid_actions:
                return ActionType.RAISE, value_amount
            return ActionType.CALL, 0

        if hand_strength >= 0.8:
            if bet_to_pot_ratio <= 0.4:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(pot_size * 0.6)
            return ActionType.CALL, 0

        if hand_strength >= 0.65:
            if bet_to_pot_ratio <= 0.3:
                if street >= 3 and ActionType.RAISE in valid_actions and random.random() < 0.2:
                    return ActionType.RAISE, int(pot_size * 0.5)
                return ActionType.CALL, 0

        if hand_strength >= 0.5:
            if bet_to_pot_ratio <= 0.2:
                return ActionType.CALL, 0

        if hand_strength >= 0.35 and bet_to_pot_ratio <= 0.1:
            return ActionType.CALL, 0

        return ActionType.FOLD, 0

    def _calculate_raise_amount(self, to_call, pot_size, stack_size, bb_amount, raise_type="standard"):
        if raise_type == "value":
            if to_call == 0:
                return min(int(bb_amount * 3), int(stack_size * 0.1))
            else:
                return min(int(to_call * 2), int(stack_size * 0.2))
        return min(int(bb_amount * 2.5), int(stack_size * 0.08))


class TightAggressive(PokerStrategy):
    def __init__(self):
        super().__init__("紧凶策略")

    def get_action(self, game_state, valid_actions):
        num_players = game_state["num_players"]
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        position_cat = self._get_position_category(game_state["player_idx"], game_state["button_idx"], num_players)
        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

        if not community_cards:
            return self._preflop_tight(hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, valid_actions)
        else:
            return self._postflop_tight(hand_strength, position_cat, to_call, pot_size, stack_size, valid_actions)

    def _preflop_tight(self, hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        should_play = self._should_play_preflop(ranks, is_paired, is_suited, position_cat)

        if not should_play:
            return ActionType.FOLD, 0

        if to_call == 0:
            raise_amount = min(int(bb_amount * 3), int(stack_size * 0.12))
            if ActionType.RAISE in valid_actions:
                return ActionType.RAISE, raise_amount
            return ActionType.CALL, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1

            if is_paired and ranks[0] >= 10:
                if ActionType.RAISE in valid_actions and stack_size > to_call * 2:
                    return ActionType.RAISE, min(int(to_call * 2.5), int(stack_size * 0.25))
                return ActionType.CALL, 0

            if pot_odds <= 0.25:
                return ActionType.CALL, 0

            return ActionType.FOLD, 0

    def _should_play_preflop(self, ranks, is_paired, is_suited, position_cat):
        if is_paired and ranks[0] >= 8:
            return True
        if ranks[0] >= 11 and ranks[1] >= 10:
            return True
        if ranks[0] >= 11 and ranks[1] >= 9 and is_suited:
            return True
        if position_cat == "late":
            if is_paired and ranks[0] >= 6:
                return True
            if ranks[0] >= 10 and ranks[1] >= 8:
                return True
            if ranks[0] >= 10 and is_suited:
                return True
        return False

    def _postflop_tight(self, hand_strength, position_cat, to_call, pot_size, stack_size, valid_actions):
        bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

        if hand_strength >= 0.88:
            if ActionType.RAISE in valid_actions:
                return ActionType.RAISE, int(pot_size * 0.7)
            return ActionType.CALL, 0

        if hand_strength >= 0.75:
            if bet_to_pot_ratio <= 0.35:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(pot_size * 0.55)
            return ActionType.CALL, 0

        if hand_strength >= 0.6:
            if bet_to_pot_ratio <= 0.25:
                return ActionType.CALL, 0

        return ActionType.FOLD, 0


class AggressiveTournamentStrategy(PokerStrategy):
    def __init__(self):
        super().__init__("激进锦标赛策略")

    def get_action(self, game_state, valid_actions):
        num_players = game_state["num_players"]
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        position_cat = self._get_position_category(game_state["player_idx"], game_state["button_idx"], num_players)
        stack_to_bb = stack_size / bb_amount

        if not community_cards:
            return self._preflop_aggressive(hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, stack_to_bb, valid_actions)
        else:
            return self._postflop_aggressive(hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, stack_to_bb, valid_actions)

    def _preflop_aggressive(self, hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, stack_to_bb, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if stack_to_bb <= 15:
            if is_paired or (ranks[0] >= 11):
                return ActionType.ALL_IN, int(stack_size)
            if ranks[0] >= 10 and ranks[1] >= 8:
                return ActionType.ALL_IN, int(stack_size)
            return ActionType.FOLD, 0

        if stack_to_bb <= 30:
            if is_paired and ranks[0] >= 9:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(stack_size * 0.5), int(bb_amount * 6))
            if ranks[0] >= 12 and ranks[1] >= 9:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(stack_size * 0.4), int(bb_amount * 5))

        raise_amount = min(int(bb_amount * 3), int(stack_size * 0.15))

        if to_call == 0:
            if is_paired and ranks[0] >= 9:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, raise_amount
            if ranks[0] >= 11 and ranks[1] >= 9:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, raise_amount
            if position_cat == "late" and ranks[0] >= 10 and is_suited:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(raise_amount * 0.8)
            return ActionType.CALL, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1

            if is_paired and ranks[0] >= 10:
                if ActionType.RAISE in valid_actions and stack_size > to_call * 2:
                    return ActionType.RAISE, min(int(to_call * 2.5), int(stack_size * 0.3))
                return ActionType.CALL, 0

            if ranks[0] >= 12 and ranks[1] >= 10:
                return ActionType.CALL, 0

            if position_cat == "late" and pot_odds < 0.2 and ranks[0] >= 10:
                return ActionType.CALL, 0

            if pot_odds < 0.15 and ranks[0] >= 9:
                return ActionType.CALL, 0

            return ActionType.FOLD, 0

    def _postflop_aggressive(self, hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, stack_to_bb, valid_actions):
        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)
        bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

        if hand_strength > 0.9:
            if ActionType.RAISE in valid_actions:
                return ActionType.RAISE, min(int(pot_size * 0.7), int(stack_size))
            return ActionType.CALL, 0

        if hand_strength > 0.75:
            if bet_to_pot_ratio < 0.4:
                if random.random() < 0.4 and ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(pot_size * 0.5)
            return ActionType.CALL, 0

        if hand_strength > 0.6:
            if bet_to_pot_ratio < 0.25 and random.random() < 0.3 and position_cat == "late":
                return ActionType.CALL, 0

        if hand_strength > 0.5:
            if bet_to_pot_ratio < 0.15:
                return ActionType.CALL, 0

        if stack_to_bb <= 10 and hand_strength > 0.4:
            return ActionType.CALL if to_call > 0 else ActionType.CHECK, 0

        return ActionType.FOLD, 0


class NitStrategy(PokerStrategy):
    def __init__(self):
        super().__init__("超紧策略")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]

        if not community_cards:
            ranks = [(c >> 8) & 0xF for c in hole_cards]
            ranks.sort(reverse=True)
            is_paired = ranks[0] == ranks[1]

            if is_paired and ranks[0] >= 10:
                if to_call == 0:
                    if ActionType.RAISE in valid_actions:
                        return ActionType.RAISE, min(int(stack_size * 0.15), 6)
                    return ActionType.CALL, 0
                elif to_call < pot_size * 0.2:
                    return ActionType.CALL, 0

            if ranks[0] >= 12 and ranks[1] >= 11 and to_call < pot_size * 0.15:
                return ActionType.CALL, 0

            return ActionType.FOLD, 0
        else:
            hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

            if hand_strength > 0.9:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(pot_size * 0.5)
                return ActionType.CALL, 0

            if hand_strength > 0.8 and to_call < pot_size * 0.2:
                return ActionType.CALL, 0

            return ActionType.FOLD, 0


class LAGStrategy(PokerStrategy):
    def __init__(self):
        super().__init__("松凶策略")

    def get_action(self, game_state, valid_actions):
        num_players = game_state["num_players"]
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        position_cat = self._get_position_category(game_state["player_idx"], game_state["button_idx"], num_players)

        if not community_cards:
            ranks = [(c >> 8) & 0xF for c in hole_cards]
            ranks.sort(reverse=True)
            is_paired = ranks[0] == ranks[1]
            is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

            if to_call == 0:
                if is_paired and ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 3), int(stack_size * 0.1))
                if ranks[0] >= 10 and ranks[1] >= 8 and ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 3), int(stack_size * 0.1))
                if position_cat == "late":
                    if ranks[0] >= 9 and is_suited and random.random() < 0.6 and ActionType.RAISE in valid_actions:
                        return ActionType.RAISE, min(int(bb_amount * 2.5), int(stack_size * 0.08))
                    if random.random() < 0.25:
                        return ActionType.CALL, 0
                return ActionType.CALL, 0
            else:
                pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                if is_paired and ranks[0] >= 8 and pot_odds < 0.3:
                    return ActionType.CALL, 0
                if ranks[0] >= 11 and pot_odds < 0.35:
                    return ActionType.CALL, 0
                if position_cat == "late" and pot_odds < 0.15 and ranks[0] >= 9:
                    return ActionType.CALL, 0
                if random.random() < 0.1 and pot_odds < 0.1:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
        else:
            hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)
            bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

            if hand_strength > 0.8:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(pot_size * 0.6)
                return ActionType.CALL, 0
            if hand_strength > 0.6 and bet_to_pot_ratio < 0.3:
                if random.random() < 0.3 and ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(pot_size * 0.3)
                return ActionType.CALL, 0
            if hand_strength > 0.4 and bet_to_pot_ratio < 0.15 and random.random() < 0.5:
                return ActionType.CALL, 0
            return ActionType.FOLD, 0


class TournamentMaster(PokerStrategy):
    def __init__(self):
        super().__init__("锦标赛大师")

    def get_action(self, game_state, valid_actions):
        num_players = game_state["num_players"]
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        position_cat = self._get_position_category(game_state["player_idx"], game_state["button_idx"], num_players)
        stack_to_bb = stack_size / bb_amount

        if stack_to_bb <= 8:
            return self._push_or_fold(hole_cards, to_call, stack_size)

        if not community_cards:
            return self._tournament_preflop(hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, stack_to_bb, valid_actions)
        else:
            return self._tournament_postflop(hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, valid_actions)

    def _push_or_fold(self, hole_cards, to_call, stack_size):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]

        if is_paired:
            if ranks[0] >= 6:
                return ActionType.ALL_IN, int(stack_size)
        elif ranks[0] >= 11:
            return ActionType.ALL_IN, int(stack_size)
        elif ranks[0] >= 10 and ranks[1] >= 9:
            return ActionType.ALL_IN, int(stack_size)
        elif ranks[0] >= 9 and ranks[1] >= 7:
            return ActionType.ALL_IN, int(stack_size)
        return ActionType.FOLD, 0

    def _tournament_preflop(self, hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, stack_to_bb, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)
        gap = ranks[0] - ranks[1]

        raise_amount = min(int(bb_amount * 3), int(stack_size * 0.12))

        if to_call == 0:
            if is_paired and ranks[0] >= 9 and ActionType.RAISE in valid_actions:
                return ActionType.RAISE, raise_amount
            if ranks[0] >= 12 and ranks[1] >= 10 and ActionType.RAISE in valid_actions:
                return ActionType.RAISE, raise_amount
            if ranks[0] >= 11 and ranks[1] >= 9 and gap <= 1 and ActionType.RAISE in valid_actions:
                return ActionType.RAISE, raise_amount
            if position_cat == "late":
                if is_paired and ranks[0] >= 7 and ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(raise_amount * 0.8)
                if ranks[0] >= 10 and gap <= 2 and is_suited and ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, int(raise_amount * 0.8)
            return ActionType.CALL, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
            if is_paired and ranks[0] >= 10:
                if ActionType.RAISE in valid_actions and stack_size > to_call * 2.5:
                    return ActionType.RAISE, min(int(to_call * 3), int(stack_size * 0.3))
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 10:
                return ActionType.CALL, 0
            if ranks[0] >= 11 and ranks[1] >= 9 and pot_odds < 0.25:
                return ActionType.CALL, 0
            if position_cat == "late" and pot_odds < 0.2:
                if is_paired and ranks[0] >= 8:
                    return ActionType.CALL, 0
                if ranks[0] >= 10 and gap <= 2:
                    return ActionType.CALL, 0
            return ActionType.FOLD, 0

    def _tournament_postflop(self, hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, valid_actions):
        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)
        bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

        if hand_strength > 0.88:
            raise_amt = int(pot_size * 0.7)
            if ActionType.RAISE in valid_actions and stack_size > raise_amt:
                return ActionType.RAISE, raise_amt
            return ActionType.CALL, 0
        if hand_strength > 0.75:
            if bet_to_pot_ratio < 0.35 and random.random() < 0.35 and ActionType.RAISE in valid_actions:
                return ActionType.RAISE, int(pot_size * 0.5)
            return ActionType.CALL, 0
        if hand_strength > 0.6 and bet_to_pot_ratio < 0.25:
            return ActionType.CALL, 0
        if hand_strength > 0.45 and bet_to_pot_ratio < 0.15 and position_cat == "late" and random.random() < 0.4:
            return ActionType.CALL, 0
        return ActionType.FOLD, 0


class ValueBettingStrategy(PokerStrategy):
    def __init__(self):
        super().__init__("价值下注策略")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]
        player_idx = game_state["player_idx"]
        button_idx = game_state["button_idx"]
        num_players = game_state["num_players"]

        position_cat = self._get_position_category(player_idx, button_idx, num_players)
        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

        if not community_cards:
            return self._preflop_calling_station(hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, valid_actions)
        else:
            return self._postflop_calling_station(hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, hand_strength, valid_actions)

    def _preflop_calling_station(self, hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if to_call == 0:
            if is_paired and ranks[0] >= 10:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 2.5), int(stack_size * 0.1))
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 10:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 2), int(stack_size * 0.08))
                return ActionType.CALL, 0
            if ranks[0] >= 11 and ranks[1] >= 10 and is_suited:
                return ActionType.CALL, 0
            if position_cat == "late":
                if is_paired and ranks[0] >= 8:
                    return ActionType.CALL, 0
                if ranks[0] >= 10 and ranks[1] >= 9:
                    return ActionType.CALL, 0
            return ActionType.FOLD, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
            if is_paired and ranks[0] >= 10 and pot_odds <= 0.3:
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 11 and pot_odds <= 0.25:
                return ActionType.CALL, 0
            return ActionType.FOLD, 0

    def _postflop_calling_station(self, hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, hand_strength, valid_actions):
        street = len(community_cards)
        bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

        if hand_strength >= 0.9:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.5:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            if ActionType.RAISE in valid_actions:
                raise_amount = int(pot_size * 0.4)
                return ActionType.RAISE, raise_amount
            return ActionType.CALL, 0

        if hand_strength >= 0.78:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.4:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            raise_amount = int(pot_size * 0.3)
            if ActionType.RAISE in valid_actions and raise_amount < stack_size:
                return ActionType.RAISE, raise_amount
            return ActionType.CALL, 0

        if hand_strength >= 0.6:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.25:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            return ActionType.CALL, 0

        if hand_strength >= 0.5:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.15:
                    return ActionType.CALL, 0
            return ActionType.CALL if to_call == 0 else ActionType.FOLD, 0

        return ActionType.FOLD, 0


class ValueExtractor(PokerStrategy):
    def __init__(self):
        super().__init__("价值提取器")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

        if not community_cards:
            return self._preflop_value(hole_cards, to_call, pot_size, bb_amount, valid_actions)
        else:
            return self._postflop_value(hole_cards, community_cards, evaluator, to_call, pot_size, stack_size, hand_strength, valid_actions)

    def _preflop_value(self, hole_cards, to_call, pot_size, bb_amount, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if is_paired and ranks[0] >= 9:
            if to_call == 0:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 3), 10)
                return ActionType.CALL, 0
            elif to_call <= bb_amount * 2:
                return ActionType.CALL, 0

        if ranks[0] >= 12 and ranks[1] >= 9 and to_call <= bb_amount * 1.5:
            return ActionType.CALL, 0
        if ranks[0] >= 11 and ranks[1] >= 10 and is_suited and to_call <= bb_amount:
            return ActionType.CALL, 0
        return ActionType.FOLD, 0

    def _postflop_value(self, hole_cards, community_cards, evaluator, to_call, pot_size, stack_size, hand_strength, valid_actions):
        street = len(community_cards)

        if hand_strength >= 0.95:
            if to_call > 0:
                return ActionType.CALL, 0
            raise_size = self._get_raise_size(street, pot_size)
            if ActionType.RAISE in valid_actions and raise_size < stack_size:
                return ActionType.RAISE, raise_size
            return ActionType.CALL, 0

        if hand_strength >= 0.85:
            if to_call > 0:
                pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                if pot_odds <= 0.35:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            raise_size = int(self._get_raise_size(street, pot_size) * 0.8)
            if ActionType.RAISE in valid_actions and int(raise_size) < stack_size:
                return ActionType.RAISE, int(raise_size)
            return ActionType.CALL, 0

        if hand_strength >= 0.7:
            if to_call > 0:
                pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                if pot_odds <= 0.25:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            return ActionType.CALL, 0

        if hand_strength >= 0.55:
            if to_call > 0:
                pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                if pot_odds <= 0.15:
                    return ActionType.CALL, 0
            return ActionType.CALL if to_call == 0 else ActionType.FOLD, 0

        return ActionType.FOLD, 0

    def _get_raise_size(self, street, pot_size):
        if street == 3:
            return int(pot_size * 0.3)
        elif street == 4:
            return int(pot_size * 0.4)
        else:
            return int(pot_size * 0.5)


class StationCrusher(PokerStrategy):
    def __init__(self):
        super().__init__("跟注站粉碎机")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]
        player_idx = game_state["player_idx"]
        button_idx = game_state["button_idx"]
        num_players = game_state["num_players"]

        position_cat = self._get_position_category(player_idx, button_idx, num_players)
        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

        if not community_cards:
            return self._preflop_station(hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, valid_actions)
        else:
            return self._postflop_station(hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, hand_strength, valid_actions)

    def _preflop_station(self, hole_cards, position_cat, to_call, pot_size, stack_size, bb_amount, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if to_call == 0:
            if is_paired and ranks[0] >= 9:
                if ActionType.RAISE in valid_actions:
                    raise_amount = min(int(bb_amount * 2.5), int(stack_size * 0.08))
                    return ActionType.RAISE, raise_amount
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 10:
                if ActionType.RAISE in valid_actions:
                    raise_amount = min(int(bb_amount * 2), int(stack_size * 0.06))
                    return ActionType.RAISE, raise_amount
                return ActionType.CALL, 0
            if ranks[0] >= 11 and ranks[1] >= 9 and is_suited:
                if ActionType.RAISE in valid_actions:
                    raise_amount = min(int(bb_amount * 2), int(stack_size * 0.06))
                    return ActionType.RAISE, raise_amount
                return ActionType.CALL, 0
            if position_cat == "late":
                if is_paired and ranks[0] >= 7:
                    return ActionType.CALL, 0
                if ranks[0] >= 10 and ranks[1] >= 8:
                    return ActionType.CALL, 0
                if ranks[0] >= 9 and is_suited:
                    return ActionType.CALL, 0
            return ActionType.FOLD, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
            if is_paired and ranks[0] >= 9 and pot_odds <= 0.3:
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 11 and pot_odds <= 0.25:
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 9 and is_suited and pot_odds <= 0.2:
                return ActionType.CALL, 0
            return ActionType.FOLD, 0

    def _postflop_station(self, hole_cards, community_cards, evaluator, position_cat, to_call, pot_size, stack_size, hand_strength, valid_actions):
        street = len(community_cards)
        bet_to_pot_ratio = to_call / pot_size if pot_size > 0 else 1

        if hand_strength >= 0.92:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.5:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            if ActionType.RAISE in valid_actions:
                raise_amount = int(pot_size * 0.4)
                return ActionType.RAISE, raise_amount
            return ActionType.CALL, 0

        if hand_strength >= 0.78:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.4:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            raise_amount = int(pot_size * 0.3)
            if ActionType.RAISE in valid_actions and raise_amount < stack_size:
                return ActionType.RAISE, raise_amount
            return ActionType.CALL, 0

        if hand_strength >= 0.6:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.25:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            return ActionType.CALL, 0

        if hand_strength >= 0.45:
            if to_call > 0:
                if bet_to_pot_ratio <= 0.15:
                    return ActionType.CALL, 0
            return ActionType.CALL if to_call == 0 else ActionType.FOLD, 0

        return ActionType.FOLD, 0


class AllInCrusher(PokerStrategy):
    def __init__(self):
        super().__init__("全押粉碎机")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        evaluator = game_state["evaluator"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

        if not community_cards:
            return self._preflop_ai(hole_cards, to_call, pot_size, stack_size, bb_amount, valid_actions)
        else:
            return self._postflop_ai(hole_cards, community_cards, evaluator, to_call, pot_size, stack_size, hand_strength, valid_actions)

    def _preflop_ai(self, hole_cards, to_call, pot_size, stack_size, bb_amount, valid_actions):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if to_call == 0:
            if is_paired:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 4), int(stack_size * 0.12))
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 9:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 3.5), int(stack_size * 0.12))
                return ActionType.CALL, 0
            if ranks[0] >= 11 and ranks[1] >= 10 and is_suited:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 3), int(stack_size * 0.10))
                return ActionType.CALL, 0
            if ranks[0] >= 10 and is_suited:
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(bb_amount * 2.5), int(stack_size * 0.08))
                return ActionType.CALL, 0
            return ActionType.FOLD, 0
        else:
            pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
            if to_call > stack_size * 0.2:
                return ActionType.FOLD, 0
            if is_paired and ranks[0] >= 10:
                if ActionType.RAISE in valid_actions and stack_size > to_call * 2:
                    return ActionType.RAISE, min(int(to_call * 3), int(stack_size * 0.3))
                return ActionType.CALL, 0
            if ranks[0] >= 12 and ranks[1] >= 10:
                return ActionType.CALL, 0
            return ActionType.FOLD, 0

    def _postflop_ai(self, hole_cards, community_cards, evaluator, to_call, pot_size, stack_size, hand_strength, valid_actions):
        if hand_strength >= 0.9:
            if to_call > 0:
                return ActionType.CALL, 0
            if ActionType.RAISE in valid_actions:
                return ActionType.RAISE, min(int(pot_size * 0.7), int(stack_size * 0.25))
            return ActionType.CALL, 0

        if hand_strength >= 0.75:
            if to_call > 0:
                pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                if pot_odds <= 0.35:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            if ActionType.RAISE in valid_actions:
                return ActionType.RAISE, min(int(pot_size * 0.5), int(stack_size * 0.15))
            return ActionType.CALL, 0

        if hand_strength >= 0.55:
            if to_call > 0:
                pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                if pot_odds <= 0.2:
                    return ActionType.CALL, 0
                return ActionType.FOLD, 0
            return ActionType.CALL, 0

        return ActionType.FOLD, 0


class TrueRandom(PokerStrategy):
    def __init__(self):
        super().__init__("完全随机")

    def get_action(self, game_state, valid_actions):
        actions = [ActionType.FOLD, ActionType.CALL, ActionType.RAISE]
        weights = [0.33, 0.34, 0.33]
        action = random.choices(actions, weights=weights, k=1)[0]
        if action == ActionType.RAISE:
            return action, max(2, int(game_state["to_call"] * 2))
        return action, 0


class AntiStation(PokerStrategy):
    """抗跟注站策略 - 基于测试数据针对 simpleBot 优化"""

    def __init__(self):
        super().__init__("抗跟注站")

    def get_action(self, game_state, valid_actions):
        hole_cards = game_state["hole_cards"]
        community_cards = game_state["community_cards"]
        to_call = game_state["to_call"]
        pot_size = game_state["pot_size"]
        stack_size = game_state["stack_size"]
        bb_amount = game_state["bb_amount"]

        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if not community_cards:
            if to_call == 0:
                if ActionType.RAISE in valid_actions:
                    if is_paired or ranks[0] >= 11:
                        return ActionType.RAISE, min(int(bb_amount * 3), int(stack_size * 0.1))
                    else:
                        return ActionType.RAISE, min(int(bb_amount * 2.5), int(stack_size * 0.08))
                return ActionType.CALL, 0
            else:
                if to_call > bb_amount * 5:
                    if is_paired and ranks[0] >= 8:
                        return ActionType.CALL, 0
                    if ranks[0] >= 11:
                        return ActionType.CALL, 0
                    return ActionType.FOLD, 0
                elif to_call > bb_amount * 2:
                    if is_paired:
                        return ActionType.CALL, 0
                    if ranks[0] >= 10:
                        return ActionType.CALL, 0
                    if ranks[0] >= 8 and is_suited:
                        return ActionType.CALL, 0
                    if ranks[0] <= 7 and not is_suited:
                        return ActionType.FOLD, 0
                    return ActionType.CALL, 0
                else:
                    if is_paired:
                        return ActionType.CALL, 0
                    if ranks[0] >= 7:
                        return ActionType.CALL, 0
                    if ranks[0] <= 6 and ranks[0] - ranks[1] >= 4 and not is_suited:
                        return ActionType.FOLD, 0
                    return ActionType.CALL, 0
        else:
            evaluator = game_state["evaluator"]
            hand_strength = self.evaluate_hand_strength(hole_cards, community_cards, evaluator)

            if hand_strength >= 0.8:
                if to_call > 0:
                    if to_call < pot_size * 0.5:
                        return ActionType.CALL, 0
                    return ActionType.FOLD, 0
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(pot_size * 0.6), int(stack_size * 0.2))
                return ActionType.CALL, 0

            if hand_strength >= 0.55:
                if to_call > 0:
                    pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                    if pot_odds <= 0.2:
                        return ActionType.CALL, 0
                    return ActionType.FOLD, 0
                if ActionType.RAISE in valid_actions:
                    return ActionType.RAISE, min(int(pot_size * 0.4), int(stack_size * 0.15))
                return ActionType.CALL, 0

            if hand_strength >= 0.4:
                if to_call > 0:
                    pot_odds = to_call / (pot_size + to_call) if (pot_size + to_call) > 0 else 1
                    if pot_odds <= 0.15:
                        return ActionType.CALL, 0
                    return ActionType.FOLD, 0
                return ActionType.CALL, 0

            if to_call == 0:
                return ActionType.CHECK if ActionType.CHECK in valid_actions else ActionType.CALL, 0
            return ActionType.FOLD, 0


# 策略注册表
STRATEGIES = {
    "simple": SimpleStrategy,
    "exploit": ExploitativeStrategy,
    "tight": TightAggressive,
    "aggressive": AggressiveTournamentStrategy,
    "nit": NitStrategy,
    "lag": LAGStrategy,
    "master": TournamentMaster,
    "value": ValueBettingStrategy,
    "extractor": ValueExtractor,
    "station": StationCrusher,
    "allin": AllInCrusher,
    "random": TrueRandom,
    "antistation": AntiStation,
}


def get_strategy(name):
    """根据名称获取策略实例"""
    strategy_class = STRATEGIES.get(name.lower(), SimpleStrategy)
    return strategy_class()


def list_strategies():
    """返回所有可用策略的名称和描述"""
    return [(name, cls().name) for name, cls in STRATEGIES.items()]
