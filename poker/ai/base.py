"""AI策略 - 基类与辅助方法"""

import random
import math

from poker.game.constants import ActionType


class PokerStrategy:
    def __init__(self, name):
        self.name = name

    def get_action(self, game_state, valid_actions):
        raise NotImplementedError("子类必须实现 get_action 方法")

    def evaluate_hand_strength(self, hole_cards, community_cards, evaluator):
        if not community_cards:
            return self._preflop_strength(hole_cards)
        full_hand = hole_cards + community_cards
        rank, hand_type = evaluator.evaluate_7_cards(full_hand)
        return 1 - (rank / 7462)

    def _preflop_strength(self, hole_cards):
        ranks = [(c >> 8) & 0xF for c in hole_cards]
        ranks.sort(reverse=True)
        is_paired = ranks[0] == ranks[1]
        is_suited = (hole_cards[0] & 0xF000) == (hole_cards[1] & 0xF000)

        if is_paired:
            if ranks[0] >= 10:
                return 0.9
            elif ranks[0] >= 7:
                return 0.7
            else:
                return 0.5
        else:
            gap = ranks[0] - ranks[1]
            if ranks[0] >= 11 and gap <= 1:
                return 0.85 if is_suited else 0.75
            elif ranks[0] >= 9 and gap <= 2:
                return 0.7 if is_suited else 0.6
            elif ranks[0] >= 7 and gap <= 1:
                return 0.55 if is_suited else 0.45
            else:
                return 0.2

    def _get_position_factor(self, player_idx, button_idx, num_players):
        positions = []
        for i in range(num_players):
            pos = (i - button_idx) % num_players
            positions.append((i, pos))
        positions.sort(key=lambda x: x[1])
        for i, (p_idx, pos) in enumerate(positions):
            if p_idx == player_idx:
                return i / (num_players - 1) if num_players > 1 else 0.5
        return 0.5

    def _get_position_category(self, player_idx, button_idx, num_players):
        pos_factor = self._get_position_factor(player_idx, button_idx, num_players)
        if pos_factor < 0.33:
            return "early"
        elif pos_factor < 0.66:
            return "middle"
        else:
            return "late"
