import random
import unicodedata
from collections import defaultdict
from poker.game.constants import ActionType, Street
from poker.cards.evaluator import TableGenerator, FastEvaluator
from poker.cards.card import CardBuilder
from poker.game.player import Player
from poker.game.state import TexasHoldemEnv
from poker.ai import PokerStrategy, STRATEGIES, get_strategy


def visual_len(text):
    width = 0
    for char in text:
        if unicodedata.east_asian_width(char) in ('F', 'W', 'A') or ord(char) > 0x2000:
            width += 2
        else:
            width += 1
    return width


def v_pad(text, target_width):
    return text + " " * max(0, target_width - visual_len(text))


def format_cards(cards_int):
    return [CardBuilder.to_string(c) for c in cards_int]


def get_game_state(env, player_idx):
    player = env.players[player_idx]
    return {
        'hole_cards': player.cards,
        'community_cards': env.community_cards,
        'pot_size': env.main_pot,
        'to_call': env.highest_bet - player.bet_this_street,
        'stack_size': player.stack,
        'street': env.street,
        'player_idx': player_idx,
        'button_idx': env.button_idx,
        'num_players': env.num_players,
        'bb_amount': env.bb_amount,
        'evaluator': env.evaluator
    }


def get_position_name(player_idx, button_idx, num_players):
    if player_idx == button_idx:
        return '庄位'
    sb_idx = (button_idx + 1) % num_players
    bb_idx = (button_idx + 2) % num_players
    if player_idx == sb_idx:
        return '小盲'
    if player_idx == bb_idx:
        return '大盲'
    
    positions = []
    for i in range(num_players):
        pos = (i - button_idx) % num_players
        positions.append((i, pos))
    positions.sort(key=lambda x: x[1])
    
    for i, (p_idx, pos) in enumerate(positions):
        if p_idx == player_idx:
            pos_ratio = i / (num_players - 1) if num_players > 1 else 0.5
            if pos_ratio < 0.33:
                return '早期'
            elif pos_ratio < 0.66:
                return '中期'
            else:
                return '后期'
    return '未知'


class GameStats:
    def __init__(self):
        self.hands_played = 0
        self.hands_won = 0
        self.total_chips_won = 0
        self.position_stats = defaultdict(lambda: {'hands': 0, 'wins': 0, 'chips_won': 0, 'hands_list': []})
        self.hand_stats = []
        self.starting_stack = 0
        self.ending_stack = 0
    
    def record_hand(self, hole_cards, position, won, chips_won, hand_type):
        self.hands_played += 1
        if won:
            self.hands_won += 1
            self.total_chips_won += chips_won
        
        self.position_stats[position]['hands'] += 1
        if won:
            self.position_stats[position]['wins'] += 1
            self.position_stats[position]['chips_won'] += chips_won
        
        self.hand_stats.append({
            'hole_cards': hole_cards,
            'position': position,
            'won': won,
            'chips_won': chips_won,
            'hand_type': hand_type
        })
    
    def set_stacks(self, starting, ending):
        self.starting_stack = starting
        self.ending_stack = ending
    
    def print_summary(self):
        print("\n" + "=" * 60)
        print("📊 AI 策略统计分析报告")
        print("=" * 60)
        
        roi = ((self.ending_stack - self.starting_stack) / self.starting_stack * 100) if self.starting_stack > 0 else 0
        
        print(f"\n📈 总体表现:")
        print(f"   对局数: {self.hands_played}")
        print(f"   获胜局数: {self.hands_won}")
        print(f"   胜率: {self.hands_won / self.hands_played * 100:.1f}%")
        print(f"   总赢筹码: {self.total_chips_won}")
        print(f"   初始筹码: {self.starting_stack}")
        print(f"   最终筹码: {self.ending_stack}")
        print(f"   ROI: {roi:.1f}%")
        
        print(f"\n📍 位置分布统计:")
        print(f"   {'位置':<6} {'对局':<4} {'胜场':<4} {'胜率':<8} {'赢筹码':<8}")
        print(f"   {'-'*6} {'-'*4} {'-'*4} {'-'*8} {'-'*8}")
        
        for pos in ['庄位', '大盲', '小盲', '早期', '中期', '后期']:
            stats = self.position_stats[pos]
            if stats['hands'] == 0:
                continue
            win_rate = stats['wins'] / stats['hands'] * 100
            print(f"   {pos:<6} {stats['hands']:<4} {stats['wins']:<4} {win_rate:<8.1f}% {stats['chips_won']:<8}")
        
        print(f"\n🃏 热门手牌统计 (前10):")
        hand_counts = defaultdict(int)
        hand_wins = defaultdict(int)
        
        for h in self.hand_stats:
            hand_key = tuple(sorted(format_cards(h['hole_cards'])))
            hand_counts[hand_key] += 1
            if h['won']:
                hand_wins[hand_key] += 1
        
        sorted_hands = sorted(hand_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        print(f"   {'手牌':<12} {'对局':<4} {'胜场':<4} {'胜率':<8}")
        print(f"   {'-'*12} {'-'*4} {'-'*4} {'-'*8}")
        
        for hand, count in sorted_hands:
            wins = hand_wins.get(hand, 0)
            win_rate = wins / count * 100 if count > 0 else 0
            print(f"   {' '.join(hand):<12} {count:<4} {wins:<4} {win_rate:<8.1f}%")
        
        print(f"\n🏆 获胜手牌类型分布:")
        type_counts = defaultdict(int)
        for h in self.hand_stats:
            if h['won']:
                type_counts[h['hand_type']] += 1
        
        total_wins = sum(type_counts.values())
        for hand_type, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
            percentage = count / total_wins * 100 if total_wins > 0 else 0
            print(f"   {hand_type}: {count} 次 ({percentage:.1f}%)")
        
        print("\n" + "=" * 60)


def play_tournament(env, human_player_idx=0, ai_strategy=None, auto_play=False):
    print(f"\n🏆 === 德州扑克深度博弈环境启动 === 🏆")
    print(f"参数: 盲注 {env.sb_amount}/{env.bb_amount} | 初始筹码 {env.starting_stack} | 玩家总数 {env.num_players}")
    if ai_strategy:
        print(f"🤖 AI策略: {ai_strategy.name}")

    stats = GameStats()
    stats.set_stacks(env.starting_stack, env.starting_stack)

    bots = {}
    for i in range(env.num_players):
        if i != human_player_idx:
            bots[i] = get_strategy('simple')

    hand_count = 1

    while True:
        obs = env.reset_hand()
        if obs is None:
            winner = [p for p in env.players if p.stack > 0][0]
            stats.set_stacks(env.starting_stack, env.players[human_player_idx].stack)
            print(f"\n🎉 游戏结束！【{winner.name}】赢得了桌上的所有筹码！")
            stats.print_summary()
            break

        print(f"\n" + "=" * 50)
        print(f"🃏 第 {hand_count} 局开始")
        print("=" * 50)

        human = env.players[human_player_idx]
        human_position = get_position_name(human_player_idx, env.button_idx, env.num_players)
        human_hole_cards = []
        
        if human.stack <= 0:
            print("\n💀 您已破产，正在旁观 AI 的剩余对局...")

        is_done = False

        while not is_done:
            current_idx = env.current_player_idx
            current_player = env.players[current_idx]

            if current_idx == human_player_idx and human.is_active and not human_hole_cards:
                human_hole_cards = current_player.cards.copy()

            print(f"\n{'=' * 15} 当前局势 ({env.street.name}) {'=' * 15}")
            print(f"💰 主底池: {env.main_pot: <6} | ⬆️ 本轮最高标杆: {env.highest_bet}")
            print(f"🌍 公共牌: {format_cards(env.community_cards) if env.community_cards else '[暂无]'}")
            print("-" * 50)

            for i, p in enumerate(env.players):
                if p.stack <= 0 and not p.is_active and not p.is_all_in:
                    state_str = "💀 破产出局"
                elif not p.is_active:
                    state_str = "❌ 已弃牌"
                elif p.is_all_in:
                    state_str = "🔥 全押"
                else:
                    state_str = "🟢 局中"

                roles = []
                if i == env.button_idx: roles.append("庄")
                if i == env.sb_idx: roles.append("小盲")
                if i == env.bb_idx: roles.append("大盲")

                role_str = f"[{','.join(roles)}]" if roles else ""
                pointer_str = "👉 " if i == current_idx else "   "

                name_and_role = f"{p.name} {role_str}"
                col_player = v_pad(name_and_role, 22)
                col_state = v_pad(f"状态: {state_str}", 18)
                col_stack = v_pad(f"筹码: {p.stack}", 12)
                col_bet = f"本轮下注: {p.bet_this_street}"

                print(f"{pointer_str}{col_player} | {col_state} | {col_stack} | {col_bet}")
            print("-" * 75)

            to_call = env.highest_bet - current_player.bet_this_street

            if current_idx == human_player_idx and human.is_active:
                if ai_strategy:
                    game_state = get_game_state(env, current_idx)
                    valid_actions = [ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN]
                    action, amt = ai_strategy.get_action(game_state, valid_actions)
                    print(f"🎴 【您的手牌】: {format_cards(current_player.cards)}")
                    print(f"📍 位置: {human_position}")
                    print(f"🤖 AI决策 ({ai_strategy.name}): {action.name} " + (f"(金额: {amt})" if amt > 0 else ""))
                else:
                    print(f"🎴 【您的手牌】: {format_cards(current_player.cards)}")
                    print(f"⚖️ 需补齐跟注额: {to_call}")
                    choice = input("可选: [F]弃牌 [C]过牌/跟注 [R]加注 [A]全押 -> ").strip().upper()

                    if choice == 'F':
                        action, amt = ActionType.FOLD, 0
                    elif choice == 'R':
                        while True:
                            try:
                                amt = int(input(f"请输入加注总额 (最小 {to_call + 1}, 最大 {current_player.stack}): "))
                                if amt < to_call + 1:
                                    print(f"加注金额必须至少为 {to_call + 1}")
                                elif amt > current_player.stack:
                                    print(f"加注金额不能超过您的筹码 ({current_player.stack})")
                                else:
                                    break
                            except ValueError:
                                print("请输入有效的数字")
                        action = ActionType.RAISE
                    elif choice == 'A':
                        action, amt = ActionType.ALL_IN, current_player.stack
                    else:
                        action, amt = (ActionType.CHECK if to_call == 0 else ActionType.CALL), 0

            else:
                bot = bots.get(current_idx)
                if bot:
                    game_state = get_game_state(env, current_idx)
                    valid_actions = [ActionType.FOLD, ActionType.CALL, ActionType.RAISE, ActionType.ALL_IN]
                    action, amt = bot.get_action(game_state, valid_actions)
                    print(f"🤖 {current_player.name} 行动: {action.name} " + (f"(金额: {amt})" if amt > 0 else ""))
                else:
                    action, amt = ActionType.CALL, 0

            env.step(action, raise_amount=amt)
            is_done = env._is_done()

        print("\n" + "=" * 20 + " 本局结算 " + "=" * 20)
        print(f"🌍 最终公共牌: {format_cards(env.community_cards) if env.community_cards else '[无]'}")
        print(f"💰 结算总底池: {env.last_pot} 筹码")
        print("-" * 50)

        human_won = False
        human_chips_won = 0
        human_hand_type = ""
        
        for name, amount, hand_type in env.last_winners:
            if name == human.name:
                human_won = True
                human_chips_won = amount
                human_hand_type = hand_type

        if human_hole_cards:
            full_hand = human_hole_cards + env.community_cards
            _, t = env.evaluator.evaluate_7_cards(full_hand)
            stats.record_hand(human_hole_cards, human_position, human_won, human_chips_won, human_hand_type if human_won else t)

        if len([p for p in env.players if p.is_active]) > 1:
            for p in env.players:
                if p.is_active or p.is_all_in:
                    full_hand = p.cards + env.community_cards
                    _, t = env.evaluator.evaluate_7_cards(full_hand)
                    print(f"🎴 玩家 {v_pad(p.name, 10)}: {format_cards(p.cards)} -> {t}")
            print("-" * 50)

            print("🏆 获胜结果:")
            for name, amount, hand_type in env.last_winners:
                print(f"🎉 【{name}】 凭借 [{hand_type}] 赢得了 {amount} 筹码！")
            print("=" * 50)

        if human.stack > 0 and not auto_play:
            input("\n按 回车键 (Enter) 开始下一局...")
        hand_count += 1


if __name__ == "__main__":
    print("正在编译底层 C 级查找表引擎 (Cactus Kev Evaluator)...")
    flush_tbl, hash_tbl = TableGenerator.generate_tables()
    evaluator = FastEvaluator(flush_tbl, hash_tbl)

    print("\n" + "=" * 40)
    print("欢迎来到 Python 德州扑克训练沙盒")
    print("=" * 40)

    while True:
        mode = input("请选择模式: [H]人类对战AI [A]AI替打 -> ").strip().upper()
        if mode in ['H', 'A']:
            break
        print("请输入 H 或 A")

    ai_strategy = None
    if mode == 'A':
        print("\n可用策略:")
        for i, (key, strategy_class) in enumerate(STRATEGIES.items(), 1):
            strategy = strategy_class()
            print(f"{i}. {key} - {strategy.name}")

        while True:
            choice = input("请选择策略 (输入序号或名称): ").strip()
            if choice.isdigit():
                idx = int(choice) - 1
                if 0 <= idx < len(STRATEGIES):
                    strategy_name = list(STRATEGIES.keys())[idx]
                    ai_strategy = get_strategy(strategy_name)
                    break
            elif choice.lower() in STRATEGIES:
                ai_strategy = get_strategy(choice)
                break
            print("无效选择，请重试")

    while True:
        try:
            num_bots = int(input("请输入对手机器人数量 (建议 1-8): "))
            if num_bots >= 1:
                break
            print("至少需要 1 个对手。")
        except ValueError:
            print("请输入有效的数字。")

    STARTING_STACK = 200
    SMALL_BLIND = 1
    BIG_BLIND = 2

    players = [Player("AI玩家" if ai_strategy else "人类玩家", STARTING_STACK)]
    for i in range(1, num_bots + 1):
        players.append(Player(f"Bot_{i}", STARTING_STACK))

    env = TexasHoldemEnv(
        players=players,
        evaluator=evaluator,
        small_blind=SMALL_BLIND,
        big_blind=BIG_BLIND,
        starting_stack=STARTING_STACK
    )

    play_tournament(env, human_player_idx=0, ai_strategy=ai_strategy, auto_play=(ai_strategy is not None))