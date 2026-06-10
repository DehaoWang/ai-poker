"""
1v1 胜率测试 - 大量局数模拟
针对当前 Bot (SimpleStrategy) 进行 1v1 胜率测试
"""
import sys
sys.path.insert(0, ".")

from poker.game.player import Player
from poker.game.state import TexasHoldemEnv
from poker.cards.evaluator import TableGenerator, FastEvaluator
from poker.ai import STRATEGIES, get_strategy
from poker.game.constants import ActionType


def run_match(my_strategy_name, num_hands=1000, starting_stack=200, max_hands_per_match=5000):
    """运行一局1v1比赛直到分出胜负"""
    flush_tbl, hash_tbl = TableGenerator.generate_tables()
    evaluator = FastEvaluator(flush_tbl, hash_tbl)
    
    my_strategy = get_strategy(my_strategy_name)
    bot_strategy = get_strategy('simple')
    
    p1 = Player("Me", starting_stack)
    p2 = Player("Bot", starting_stack)
    players = [p1, p2]
    
    env = TexasHoldemEnv(players, evaluator, 1, 2, starting_stack)
    
    i_won = None
    hands_played = 0
    
    while hands_played < max_hands_per_match:
        obs = env.reset_hand()
        if obs is None:
            if p1.stack > 0:
                i_won = True
            else:
                i_won = False
            break
        
        hands_played += 1
        is_done = False
        steps = 0
        
        while not is_done and steps < 300:
            current_idx = env.current_player_idx
            current_player = env.players[current_idx]
            strategy = my_strategy if current_idx == 0 else bot_strategy
            
            game_state = {
                'hole_cards': current_player.cards,
                'community_cards': env.community_cards,
                'pot_size': env.main_pot,
                'to_call': env.highest_bet - current_player.bet_this_street,
                'stack_size': current_player.stack,
                'street': env.street,
                'player_idx': current_idx,
                'button_idx': env.button_idx,
                'num_players': env.num_players,
                'bb_amount': env.bb_amount,
                'evaluator': env.evaluator
            }
            
            valid_actions = [ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN]
            try:
                action, amt = strategy.get_action(game_state, valid_actions)
                if amt > current_player.stack:
                    amt = current_player.stack
                if amt < 0:
                    amt = 0
            except Exception as e:
                action = ActionType.FOLD
                amt = 0
            
            env.step(action, raise_amount=amt)
            is_done = env._is_done()
            steps += 1
        
        if p1.stack <= 0:
            i_won = False
            break
        if p2.stack <= 0:
            i_won = True
            break
    
    return i_won, hands_played, p1.stack, p2.stack


def test_strategy(my_strategy_name, num_matches=10, num_hands=1000):
    """测试一个策略的1v1胜率"""
    print(f"\n{'='*70}")
    print(f"测试策略: {my_strategy_name} vs simple (1v1)")
    print(f"比赛场次: {num_matches} 场, 每场最多 {num_hands} 局")
    print('='*70)
    
    wins = 0
    losses = 0
    total_hands = 0
    my_total_chips = 0
    bot_total_chips = 0
    
    for match in range(num_matches):
        i_won, hands, my_chips, bot_chips = run_match(my_strategy_name, num_hands)
        total_hands += hands
        my_total_chips += my_chips
        bot_total_chips += bot_chips
        
        if i_won is None:
            print(f"  第 {match+1:2d} 场: 平局 (打了 {hands} 局)")
        elif i_won:
            wins += 1
            print(f"  第 {match+1:2d} 场: 胜 (用 {hands} 局, 终筹码: {my_chips} vs {bot_chips})")
        else:
            losses += 1
            print(f"  第 {match+1:2d} 场: 负 (用 {hands} 局, 终筹码: {my_chips} vs {bot_chips})")
    
    win_rate = wins / num_matches * 100
    avg_hands = total_hands / num_matches
    
    print(f"\n{'─'*70}")
    print(f"结果: 胜 {wins} / 负 {losses} / 平 0")
    print(f"胜率: {win_rate:.1f}%")
    print(f"平均局数: {avg_hands:.1f}")
    print(f"我的总筹码: {my_total_chips} (净 +{my_total_chips - num_matches*200})")
    print(f"Bot总筹码: {bot_total_chips} (净 {bot_total_chips - num_matches*200})")
    return win_rate


if __name__ == "__main__":
    NUM_MATCHES = 10
    NUM_HANDS = 2000
    
    strategies_to_test = [
        'simple', 'exploit', 'tight', 'aggressive', 
        'nit', 'lag', 'master', 'value', 'extractor', 'station'
    ]
    
    print("\n" + "🎮" * 30)
    print(f" 1v1 胜率大规模测试 (vs SimpleStrategy 机器人)")
    print(f" 每场最多 {NUM_HANDS} 局, 共 {NUM_MATCHES} 场")
    print("🎮" * 30)
    
    results = {}
    for strat in strategies_to_test:
        try:
            win_rate = test_strategy(strat, NUM_MATCHES, NUM_HANDS)
            results[strat] = win_rate
        except Exception as e:
            print(f"策略 {strat} 测试出错: {e}")
            results[strat] = 0
    
    print("\n" + "=" * 70)
    print("📊 最终胜率排名")
    print("=" * 70)
    print(f"{'排名':<4} {'策略':<15} {'胜率':<10}")
    print("-" * 70)
    
    sorted_results = sorted(results.items(), key=lambda x: x[1], reverse=True)
    for rank, (strat, rate) in enumerate(sorted_results, 1):
        marker = "👑" if rank == 1 else f"  {rank}"
        print(f"{marker:<4} {strat:<15} {rate:>6.1f}%")
    
    print("=" * 70)
    best = sorted_results[0]
    print(f"\n🏆 最佳策略: {best[0]} (胜率 {best[1]:.1f}%)")
