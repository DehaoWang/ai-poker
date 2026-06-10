"""玩家数据结构"""


class Player:
    def __init__(self, name, stack):
        self.name = name
        self.stack = int(stack)
        self.cards = []
        self.is_active = True
        self.is_all_in = False
        self.bet_this_street = 0
        self.has_acted_this_street = False
        self.invested_this_hand = 0

    def act_bet(self, amount):
        amount = int(amount)
        actual_bet = min(amount, int(self.stack))
        self.stack = int(self.stack) - actual_bet
        self.bet_this_street = int(self.bet_this_street) + actual_bet
        self.invested_this_hand = int(self.invested_this_hand) + actual_bet

        if self.stack == 0:
            self.is_all_in = True
        return actual_bet

    def reset_for_new_hand(self):
        self.cards = []
        self.is_active = True if self.stack > 0 else False
        self.is_all_in = False
        self.bet_this_street = 0
        self.has_acted_this_street = False
        self.invested_this_hand = 0
