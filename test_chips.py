import sys
sys.path.insert(0, ".")

from poker.game.player import Player
from poker.cards.deck import Deck
from poker.game.state import TexasHoldemEnv
from poker.cards.evaluator import TableGenerator, FastEvaluator
from poker.game.constants import ActionType

print("=" * 60)
print("测试 1: 整数类型检查")
print("=" * 60)
p = Player("TestPlayer", 200)
print(f"初始筹码: {p.stack} (类型: {type(p.stack).__name__})")
p.act_bet(10.5)
print(f"下注后筹码: {p.stack} (类型: {type(p.stack).__name__})")
assert isinstance(p.stack, int), f"筹码应该是 int 类型，却是 {type(p.stack).__name__}"
assert p.stack == 190, f"筹码应该是 190 (int(10.5) = 10)，却是 {p.stack}"
print("✓ 筹码整数转换正确")

print("\n" + "=" * 60)
print("测试 2: 完整游戏流程")
print("=" * 60)

flush_tbl, hash_tbl = TableGenerator.generate_tables()
evaluator = FastEvaluator(flush_tbl, hash_tbl)

players = [
    Player("Alice", 200),
    Player("Bob", 200),
    Player("Charlie", 200),
    Player("Dave", 200),
]

env = TexasHoldemEnv(players, evaluator, 1, 2, 200)

for hand in range(50):
    obs = env.reset_hand()
    if obs is None:
        break

    is_done = False
    steps = 0
    while not is_done and steps < 200:
        current_idx = env.current_player_idx
        current_player = env.players[current_idx]

        if current_player.bet_this_street < env.highest_bet:
            action = ActionType.CALL if env.highest_bet - current_player.bet_this_street <= current_player.stack // 10 else ActionType.FOLD
        else:
            action = ActionType.CHECK

        env.step(action)
        is_done = env._is_done()
        steps += 1

    for p in players:
        assert isinstance(p.stack, int), f"{p.name} 筹码应该是 int，却是 {type(p.stack).__name__}"
        assert p.stack >= 0, f"{p.name} 筹码不应该为负，却为 {p.stack}"

    total_stack = sum(p.stack for p in players)
    assert total_stack == 800, f"总筹码应该是 800，却是 {total_stack}"

print(f"✓ 进行了 {hand + 1} 局测试，所有筹码类型正确，总筹码守恒")

print("\n" + "=" * 60)
print("测试 3: 带加注的游戏")
print("=" * 60)

players2 = [
    Player("Alice", 200),
    Player("Bob", 200),
    Player("Charlie", 200),
]

env2 = TexasHoldemEnv(players2, evaluator, 1, 2, 200)

for hand in range(100):
    obs = env2.reset_hand()
    if obs is None:
        break

    is_done = False
    steps = 0
    while not is_done and steps < 200:
        current_idx = env2.current_player_idx
        current_player = env2.players[current_idx]

        to_call = env2.highest_bet - current_player.bet_this_street
        r = (current_idx * 7 + hand * 3) % 10

        if r < 3 and to_call == 0 and current_player.stack > 10:
            action, amt = ActionType.RAISE, 5
        elif r < 6 and to_call > 0 and to_call < current_player.stack:
            action, amt = ActionType.CALL, 0
        elif r < 7 and to_call == 0:
            action, amt = ActionType.CHECK, 0
        else:
            action, amt = ActionType.FOLD, 0

        env2.step(action, raise_amount=amt)
        is_done = env2._is_done()
        steps += 1

    for p in players2:
        assert isinstance(p.stack, int), f"{p.name} 筹码应该是 int，却是 {type(p.stack).__name__}"
        assert p.stack >= 0, f"{p.name} 筹码不应该为负，却为 {p.stack}"

    total_stack = sum(p.stack for p in players2)
    assert total_stack == 600, f"总筹码应该是 600，却是 {total_stack}"

print(f"✓ 进行了 {hand + 1} 局带加注的测试，所有筹码类型正确，总筹码守恒")

print("\n" + "=" * 60)
print("所有测试通过！✓")
print("=" * 60)
