"""牌力评估：Cactus Kev 算法实现"""

import itertools


class TableGenerator:
    """动态生成 Cactus Kev 核心双表"""

    PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41]

    @staticmethod
    def generate_tables():
        valid_combos = []
        for combo in itertools.combinations_with_replacement(range(13), 5):
            counts = {r: combo.count(r) for r in set(combo)}
            if max(counts.values()) <= 4:
                valid_combos.append((combo, counts))

        flush_list, non_flush_list = [], []

        for combo, counts in valid_combos:
            pattern = tuple(sorted([(c, r) for r, c in counts.items()], reverse=True))
            is_flush_possible = max(counts.values()) == 1
            is_straight = False

            if is_flush_possible:
                ranks = [r for c, r in pattern]
                if ranks[0] - ranks[4] == 4:
                    is_straight = True
                elif ranks == [12, 3, 2, 1, 0]:
                    is_straight = True
                    pattern = ((1, 3), (1, 2), (1, 1), (1, 0), (1, 12))

            prime_product = 1
            for rank in combo:
                prime_product *= TableGenerator.PRIMES[rank]

            if is_straight and is_flush_possible:
                flush_list.append((1, pattern, combo))
                non_flush_list.append((5, pattern, prime_product))
            elif pattern[0][0] == 4:
                non_flush_list.append((2, pattern, prime_product))
            elif pattern[0][0] == 3 and pattern[1][0] == 2:
                non_flush_list.append((3, pattern, prime_product))
            elif is_flush_possible:
                flush_list.append((4, pattern, combo))
                non_flush_list.append((9, pattern, prime_product))
            elif pattern[0][0] == 3:
                non_flush_list.append((6, pattern, prime_product))
            elif pattern[0][0] == 2 and pattern[1][0] == 2:
                non_flush_list.append((7, pattern, prime_product))
            elif pattern[0][0] == 2:
                non_flush_list.append((8, pattern, prime_product))

        flush_list.sort(key=lambda x: (x[0], tuple(-val for c, r in x[1] for val in (c, r))))
        non_flush_list.sort(key=lambda x: (x[0], tuple(-val for c, r in x[1] for val in (c, r))))

        FLUSH_TABLE = {}
        rank = 1
        for cat, _, combo in flush_list:
            if cat == 4 and rank < 323:
                rank = 323
            bitmask = 0
            for r in combo:
                bitmask |= (1 << r)
            FLUSH_TABLE[bitmask] = rank
            rank += 1

        HASH_TABLE = {}
        rank = 11
        for cat, _, prime_product in non_flush_list:
            if cat == 5 and rank < 1600:
                rank = 1600
            if cat == 6 and rank < 1610:
                rank = 1610
            if cat == 9 and rank < 6186:
                rank = 6186
            HASH_TABLE[prime_product] = rank
            rank += 1

        return FLUSH_TABLE, HASH_TABLE


class FastEvaluator:
    def __init__(self, flush_table, hash_table):
        self.FLUSH_TABLE = flush_table
        self.HASH_TABLE = hash_table

    def evaluate_5_cards(self, cards):
        is_flush = (cards[0] & cards[1] & cards[2] & cards[3] & cards[4]) & 0xF000
        if is_flush:
            rank_mask = (cards[0] | cards[1] | cards[2] | cards[3] | cards[4]) >> 16
            rank_score = self.FLUSH_TABLE[rank_mask]
        else:
            prime_product = (
                (cards[0] & 0xFF) * (cards[1] & 0xFF) * (cards[2] & 0xFF)
                * (cards[3] & 0xFF) * (cards[4] & 0xFF)
            )
            rank_score = self.HASH_TABLE[prime_product]
        return rank_score, self._get_class(rank_score)

    def evaluate_7_cards(self, cards):
        """从 7 张牌中找出最优 5 张"""
        best_rank = 9999
        best_type = ""
        for combo in itertools.combinations(cards, 5):
            rank, t = self.evaluate_5_cards(combo)
            if rank < best_rank:
                best_rank = rank
                best_type = t
        return best_rank, best_type

    def _get_class(self, rank):
        if rank > 6185:
            return "高牌 (High Card)"
        if rank > 3325:
            return "一对 (One Pair)"
        if rank > 2467:
            return "两对 (Two Pair)"
        if rank > 1609:
            return "三条 (Three of a Kind)"
        if rank > 1599:
            return "顺子 (Straight)"
        if rank > 322:
            return "同花 (Flush)"
        if rank > 166:
            return "葫芦 (Full House)"
        if rank > 10:
            return "四条 (Four of a Kind)"
        return "同花顺 (Straight Flush)"
