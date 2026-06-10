"""卡牌编码：32位整数的构建与解析"""


class CardBuilder:
    """将字符串底牌转化为 32 位整数"""

    PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41]
    RANK_TO_INT = {
        "2": 0, "3": 1, "4": 2, "5": 3, "6": 4, "7": 5, "8": 6,
        "9": 7, "T": 8, "J": 9, "Q": 10, "K": 11, "A": 12,
    }
    SUIT_TO_INT = {"s": 1, "h": 2, "d": 4, "c": 8}

    @staticmethod
    def build(rank_str, suit_str):
        rank_int = CardBuilder.RANK_TO_INT[rank_str]
        suit_int = CardBuilder.SUIT_TO_INT[suit_str]
        prime = CardBuilder.PRIMES[rank_int]
        bitmask = 1 << (16 + rank_int)
        return bitmask | (suit_int << 12) | (rank_int << 8) | prime

    @staticmethod
    def to_string(card_int):
        """将 32 位整数反向转为可读字符串"""
        if card_int == 0:
            return "Unknown"
        rank_int = (card_int >> 8) & 0xF
        suit_int = (card_int >> 12) & 0xF
        rank_str = list(CardBuilder.RANK_TO_INT.keys())[rank_int]
        suit_str = {1: "♠", 2: "♥", 4: "♦", 8: "♣"}[suit_int]
        return f"{rank_str}{suit_str}"
