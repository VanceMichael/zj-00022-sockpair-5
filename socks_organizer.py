#!/usr/bin/env python3

import csv
import argparse
from collections import defaultdict

PATTERN_ALIASES = {
    '纯 色': '纯色',
    '素色': '纯色',
    '波点': '圆点',
    '斜纹': '条纹',
    '格子纹': '格子',
}

SIZE_ALIASES = {
    'S': 's',
    'M': 'm',
    'L': 'l',
    'XL': 'xl',
    'XXL': 'xxl',
}

FIELDS = ('颜色', '尺码', '花纹', '左右脚标记', '磨损程度', '所在收纳盒')


# 一、记录读取与字段清洗

def load_socks(filepath):
    socks = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):
            socks.append({
                '行号': row_num,
                '颜色': row['颜色'],
                '尺码': row['尺码'],
                '花纹': row['花纹'],
                '左右脚标记': row['左右脚标记'],
                '磨损程度': row['磨损程度'],
                '所在收纳盒': row['所在收纳盒'],
            })
    return socks


def normalize_size(value):
    size_raw = value.strip() if value else ''
    size_lower = size_raw.lower()
    return SIZE_ALIASES.get(size_lower, size_lower), size_raw


def normalize_pattern(value):
    pattern_raw = value.strip() if value else ''
    pattern = PATTERN_ALIASES.get(pattern_raw, pattern_raw)
    return PATTERN_ALIASES.get(pattern, pattern), pattern_raw


def normalize_wear(value):
    try:
        return int(value) if value.strip() else None
    except ValueError:
        return None


def normalize_sock(sock):
    raw = {field: sock[field] for field in FIELDS}

    color = sock['颜色'].strip() if sock['颜色'] else ''
    size, size_raw = normalize_size(sock['尺码'])
    pattern, pattern_raw = normalize_pattern(sock['花纹'])
    side_raw = sock['左右脚标记'].strip().upper() if sock['左右脚标记'] else ''
    side = side_raw if side_raw in ('L', 'R') else side_raw
    wear = normalize_wear(sock['磨损程度'])
    box = sock['所在收纳盒'].strip() if sock['所在收纳盒'] else ''

    record = {
        '编号': sock['行号'],
        '行号': sock['行号'],
        '颜色': color,
        '尺码': size,
        '花纹': pattern,
        '左右脚': side,
        '左右脚标记': side,
        '磨损等级': wear,
        '磨损程度': wear,
        '所在收纳盒': box,
        '配对键': (color, size, pattern),
        '_raw': raw,
        '_normalized': {
            '颜色': color != raw['颜色'],
            '尺码': size != size_raw,
            '花纹': pattern != raw['花纹'],
            '左右脚标记': side != raw['左右脚标记'],
            '磨损程度': wear != raw['磨损程度'] if raw['磨损程度'] else False,
            '所在收纳盒': box != raw['所在收纳盒'],
        }
    }
    return record


def clean_sock_records(socks):
    return [normalize_sock(sock) for sock in socks]


# 二、成双匹配

def group_socks(socks):
    groups = defaultdict(list)
    for sock in socks:
        groups[sock['配对键']].append(sock)
    return groups


def clean_reasons(sock, side_label=''):
    reasons = []
    prefix = f'{side_label}' if side_label else ''
    for field in ('颜色', '尺码', '花纹', '左右脚标记'):
        if sock['_normalized'][field]:
            label = '左右脚' if field == '左右脚标记' else field
            reasons.append(f'{prefix}{label}清洗: "{sock["_raw"][field]}"→"{sock[field]}"')
    return reasons


def wear_match_reason(left, right, wear_diff):
    if wear_diff == 0:
        return '磨损程度相同'
    if wear_diff == 1:
        return f'磨损差异较小({left["磨损等级"]} vs {right["磨损等级"]})'
    if wear_diff >= 3:
        return f'磨损差异较大({left["磨损等级"]} vs {right["磨损等级"]})'
    return f'磨损差异({left["磨损等级"]} vs {right["磨损等级"]})'


def build_pair(left, right, wear_diff):
    reasons = []
    reasons.extend(clean_reasons(left))
    reasons.extend(clean_reasons(right, '右脚'))
    reasons.append(wear_match_reason(left, right, wear_diff))

    return {
        'l': left,
        'r': right,
        'wear_diff': wear_diff,
        'issue': '磨损差异大' if wear_diff >= 3 else None,
        'pair_reason': '; '.join(reasons) if reasons else '颜色、尺码、花纹完全匹配'
    }


def greedy_match(l_socks, r_socks):
    pairs = []
    used_r = set()

    for l_sock in sorted(l_socks, key=lambda x: x['磨损等级']):
        best_match = None
        best_diff = float('inf')

        for i, r_sock in enumerate(r_socks):
            if i in used_r:
                continue
            wear_diff = abs(l_sock['磨损等级'] - r_sock['磨损等级'])
            if wear_diff < best_diff:
                best_diff = wear_diff
                best_match = i

        if best_match is not None:
            used_r.add(best_match)
            pairs.append(build_pair(l_sock, r_socks[best_match], best_diff))

    return pairs


def split_by_side(socks):
    return (
        [s for s in socks if s['左右脚'] == 'L'],
        [s for s in socks if s['左右脚'] == 'R'],
    )


def find_unpaired(side_socks, pairs, pair_side):
    paired_rows = {pair[pair_side]['编号'] for pair in pairs}
    return [sock for sock in side_socks if sock['编号'] not in paired_rows]


# 三、异常判定

def validate_record_fields(sock):
    conflicts = []
    if sock['左右脚'] not in ('L', 'R'):
        conflicts.append({
            'type': '左右脚标记非法',
            'detail': f'行号({sock["编号"]}) 左右脚标记值为"{sock["_raw"]["左右脚标记"]}"，无法识别',
            'socks': [sock],
            'row_nums': [sock['编号']]
        })

    if sock['磨损等级'] is None:
        conflicts.append({
            'type': '磨损程度非法',
            'detail': f'行号({sock["编号"]}) 磨损程度值为"{sock["_raw"]["磨损程度"]}"，无法解析为数字',
            'socks': [sock],
            'row_nums': [sock['编号']]
        })

    for field in ('颜色', '尺码', '花纹'):
        if not sock[field]:
            conflicts.append({
                'type': f'{field}缺失',
                'detail': f'行号({sock["编号"]}) {field}字段为空',
                'socks': [sock],
                'row_nums': [sock['编号']]
            })
    return conflicts


def format_box_distribution(sock_list):
    boxes = set(s['所在收纳盒'] for s in sock_list)
    return ', '.join(
        f'{box}(行号{",".join(str(s["编号"]) for s in sock_list if s["所在收纳盒"] == box)})'
        for box in boxes
    )


def validate_same_side_box_conflicts(socks):
    conflicts = []
    groups = defaultdict(lambda: {'L': [], 'R': []})
    for sock in socks:
        if sock['左右脚'] in ('L', 'R'):
            groups[sock['配对键']][sock['左右脚']].append(sock)

    for key, sides in groups.items():
        for side, sock_list in sides.items():
            if len(sock_list) >= 2:
                boxes = set(s['所在收纳盒'] for s in sock_list)
                if len(boxes) > 1:
                    conflicts.append({
                        'type': '盒号冲突',
                        'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(sock_list)}只{side}脚，分布在多个收纳盒：{format_box_distribution(sock_list)}',
                        'socks': sock_list,
                        'row_nums': [s['编号'] for s in sock_list]
                    })
    return conflicts


def validate_hard_conflicts(socks):
    conflicts = []
    for sock in socks:
        conflicts.extend(validate_record_fields(sock))
    conflicts.extend(validate_same_side_box_conflicts(socks))
    return conflicts


def build_single(sock, missing_side):
    reasons = [missing_side]
    reasons.extend(clean_reasons(sock))
    return {'sock': sock, 'reason': '; '.join(reasons)}


def append_unpaired_conflict(result, key, unpaired, side_name):
    if len(unpaired) < 2:
        return False

    boxes = set(s['所在收纳盒'] for s in unpaired)
    if len(boxes) > 1:
        result['conflicts'].append({
            'type': '重复登记',
            'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(unpaired)}只{side_name}脚未配对，分布在多个收纳盒：{format_box_distribution(unpaired)}'
        })
    else:
        row_nums = ', '.join(str(s['编号']) for s in unpaired)
        result['conflicts'].append({
            'type': '同款多只',
            'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(unpaired)}只{side_name}脚未配对，行号({row_nums})'
        })
    return True


def append_side_imbalance_conflicts(result, key, l_socks, r_socks):
    if len(l_socks) > 0 and len(r_socks) == 0:
        result['conflicts'].append({
            'type': '左右脚不平衡',
            'detail': f'{key[0]} {key[1]}码 {key[2]} 全部是左脚，共{len(l_socks)}只'
        })

    if len(r_socks) > 0 and len(l_socks) == 0:
        result['conflicts'].append({
            'type': '左右脚不平衡',
            'detail': f'{key[0]} {key[1]}码 {key[2]} 全部是右脚，共{len(r_socks)}只'
        })


def analyze_group(key, socks):
    l_socks, r_socks = split_by_side(socks)
    pairs = greedy_match(l_socks, r_socks)
    unpaired_l = find_unpaired(l_socks, pairs, 'l')
    unpaired_r = find_unpaired(r_socks, pairs, 'r')

    result = {
        'key': key,
        'total': len(socks),
        'l_count': len(l_socks),
        'r_count': len(r_socks),
        'l_socks': l_socks,
        'r_socks': r_socks,
        'pairs': pairs,
        'single': [],
        'conflicts': [],
        'discard_suggestions': [pair for pair in pairs if pair['issue']]
    }

    for sock in unpaired_l:
        result['single'].append(build_single(sock, '缺右脚'))
    for sock in unpaired_r:
        result['single'].append(build_single(sock, '缺左脚'))

    has_multi_conflict = append_unpaired_conflict(result, key, unpaired_l, '左')
    has_multi_conflict = append_unpaired_conflict(result, key, unpaired_r, '右') or has_multi_conflict

    if not has_multi_conflict:
        append_side_imbalance_conflicts(result, key, l_socks, r_socks)

    return result


# 四、收纳盒汇总

def get_box_stats(socks):
    stats = defaultdict(lambda: {'total': 0, 'l': 0, 'r': 0})
    for sock in socks:
        box = sock['所在收纳盒']
        stats[box]['total'] += 1
        if sock['左右脚'] == 'L':
            stats[box]['l'] += 1
        else:
            stats[box]['r'] += 1
    return dict(stats)


def find_cross_box_pairs(all_results):
    suggestions = []
    for result in all_results:
        for pair in result['pairs']:
            l_box = pair['l']['所在收纳盒']
            r_box = pair['r']['所在收纳盒']
            if l_box != r_box:
                suggestions.append({
                    'type': '跨盒移动',
                    '颜色': result['key'][0],
                    '尺码': result['key'][1],
                    '花纹': result['key'][2],
                    'l_sock': pair['l'],
                    'r_sock': pair['r'],
                    'from_box': l_box,
                    'to_box': r_box,
                    'reason': f'同对袜子分跨两个收纳盒：左脚在{l_box}，右脚在{r_box}'
                })
    return suggestions


def find_mixing_groups(socks):
    box_groups = defaultdict(lambda: defaultdict(list))
    for sock in socks:
        box_groups[sock['所在收纳盒']][sock['配对键']].append(sock)

    suggestions = []
    for box, groups in box_groups.items():
        group_count = len(groups)
        if group_count > 1:
            for key, sock_list in groups.items():
                if len(sock_list) >= 2:
                    suggestions.append({
                        'type': '同款多双混放',
                        '颜色': key[0],
                        '尺码': key[1],
                        '花纹': key[2],
                        'box': box,
                        'sock_count': len(sock_list),
                        'socks': sock_list,
                        'reason': f'{box}中有{group_count}种不同款式，建议按款式分组收纳'
                    })
    return suggestions


def find_search_priorities(single_socks):
    priorities = []
    for single in single_socks:
        sock = single['sock']
        priority_score = 0

        if sock['磨损等级'] <= 2:
            priority_score += 10
        elif sock['磨损等级'] <= 3:
            priority_score += 5

        priority_score += (5 - sock['磨损等级'])

        priorities.append({
            'sock': sock,
            'reason': single['reason'],
            'priority': priority_score,
            'priority_label': '高' if priority_score >= 12 else '中' if priority_score >= 8 else '低'
        })

    priorities.sort(key=lambda x: x['priority'], reverse=True)
    return priorities


def build_analysis(socks):
    normalized_socks = clean_sock_records(socks)
    hard_conflicts = validate_hard_conflicts(normalized_socks)
    valid_socks = [s for s in normalized_socks if s['左右脚'] in ('L', 'R') and s['磨损等级'] is not None]
    all_results = [analyze_group(key, group) for key, group in group_socks(valid_socks).items()]

    matched_pairs = []
    single_socks = []
    discard_pairs = []
    all_conflicts = list(hard_conflicts)
    used_socks = set()

    for result in all_results:
        for pair in result['pairs']:
            if pair['issue']:
                discard_pairs.append(pair)
            else:
                matched_pairs.append(pair)
            used_socks.add(pair['l']['编号'])
            used_socks.add(pair['r']['编号'])

        for single in result['single']:
            if single['sock']['编号'] not in used_socks:
                single_socks.append(single)
                used_socks.add(single['sock']['编号'])

        all_conflicts.extend(result['conflicts'])

    return {
        'socks': socks,
        'normalized_socks': normalized_socks,
        'valid_socks': valid_socks,
        'all_results': all_results,
        'matched_pairs': matched_pairs,
        'single_socks': single_socks,
        'discard_pairs': discard_pairs,
        'all_conflicts': all_conflicts,
        'box_stats': get_box_stats(normalized_socks),
        'cross_box_suggestions': find_cross_box_pairs(all_results),
        'mixing_suggestions': find_mixing_groups(normalized_socks),
        'search_priorities': find_search_priorities(single_socks),
    }


# 五、报告输出

def append_pair_lines(report_lines, pairs, reason_label):
    for i, pair in enumerate(pairs, 1):
        l = pair['l']
        r = pair['r']
        report_lines.append(f'{i}. {l["颜色"]} {l["尺码"]}码 {l["花纹"]}')
        report_lines.append(f'   ├── 左脚: {l["所在收纳盒"]} | 磨损{l["磨损等级"]} | 行号({l["编号"]})')
        report_lines.append(f'   └── 右脚: {r["所在收纳盒"]} | 磨损{r["磨损等级"]} | 行号({r["编号"]})')
        report_lines.append(f'   → {reason_label}: {pair["pair_reason"]}')


def append_pair_section(report_lines, matched_pairs):
    report_lines.append('\n【一、可配对清单】')
    report_lines.append(f'共 {len(matched_pairs)} 对可配对')
    report_lines.append('-' * 50)
    append_pair_lines(report_lines, matched_pairs, '配对原因')


def append_single_section(report_lines, single_socks):
    report_lines.append('\n【二、待寻找清单】')
    report_lines.append(f'共 {len(single_socks)} 只单只')
    report_lines.append('-' * 50)
    for i, single in enumerate(single_socks, 1):
        sock = single['sock']
        report_lines.append(f'{i}. {sock["颜色"]} {sock["尺码"]}码 {sock["花纹"]} | {sock["左右脚"]}脚')
        report_lines.append(f'   ├── 位置: {sock["所在收纳盒"]} | 磨损: {sock["磨损等级"]} | 行号({sock["编号"]})')
        report_lines.append(f'   → 遗留原因: {single["reason"]}')


def append_discard_section(report_lines, discard_pairs):
    report_lines.append('\n【三、建议丢弃清单】')
    report_lines.append(f'共 {len(discard_pairs)} 对建议丢弃')
    report_lines.append('-' * 50)
    append_pair_lines(report_lines, discard_pairs, '丢弃原因')


def append_conflict_section(report_lines, all_conflicts):
    report_lines.append('\n【四、异常情况提示】')
    report_lines.append(f'共 {len(all_conflicts)} 条异常')
    report_lines.append('-' * 50)
    for i, conflict in enumerate(all_conflicts, 1):
        report_lines.append(f'{i}. [{conflict["type"]}] {conflict["detail"]}')


def append_box_section(report_lines, box_stats):
    report_lines.append('\n【五、收纳盒统计】')
    report_lines.append('-' * 50)
    for box, stats in box_stats.items():
        balance = stats['l'] - stats['r']
        balance_str = f'（{balance:+d}）' if balance != 0 else ''
        report_lines.append(f'{box}: 共{stats["total"]}只 | 左脚{stats["l"]}只 | 右脚{stats["r"]}只 {balance_str}')


def append_adjustment_section(report_lines, cross_box_suggestions, mixing_suggestions, search_priorities):
    report_lines.append('\n【六、收纳调整建议】')
    report_lines.append('-' * 50)

    report_lines.append('\n◆ 跨盒移动建议：')
    if cross_box_suggestions:
        for i, suggestion in enumerate(cross_box_suggestions, 1):
            report_lines.append(f'{i}. [{suggestion["颜色"]} {suggestion["尺码"]}码 {suggestion["花纹"]}] 将{suggestion["from_box"]}的{suggestion["l_sock"]["左右脚"]}脚移至{suggestion["to_box"]}')
            report_lines.append(f'   → 原因：{suggestion["reason"]}')
            report_lines.append(f'   → 涉及行号：({suggestion["l_sock"]["编号"]},{suggestion["r_sock"]["编号"]})')
    else:
        report_lines.append('   无跨盒配对情况')

    report_lines.append('\n◆ 同款多双混放建议：')
    if mixing_suggestions:
        for i, suggestion in enumerate(mixing_suggestions, 1):
            report_lines.append(f'{i}. [{suggestion["颜色"]} {suggestion["尺码"]}码 {suggestion["花纹"]}] 在{suggestion["box"]}中有{suggestion["sock_count"]}只')
            report_lines.append(f'   → 原因：{suggestion["reason"]}')
            row_nums = ', '.join(str(s['编号']) for s in suggestion['socks'])
            report_lines.append(f'   → 涉及行号：({row_nums})')
    else:
        report_lines.append('   无同款多双混放情况')

    report_lines.append('\n◆ 待寻找优先级：')
    if search_priorities:
        for i, priority in enumerate(search_priorities, 1):
            sock = priority['sock']
            report_lines.append(f'{i}. [{priority["priority_label"]}] {sock["颜色"]} {sock["尺码"]}码 {sock["花纹"]} | {sock["左右脚"]}脚')
            report_lines.append(f'   → 位置：{sock["所在收纳盒"]} | 磨损：{sock["磨损等级"]} | 行号({sock["编号"]})')
            report_lines.append(f'   → 原因：{priority["reason"]}')
    else:
        report_lines.append('   无待寻找单只袜子')


def generate_report(socks):
    analysis = build_analysis(socks)
    report_lines = []
    report_lines.append('=' * 70)
    report_lines.append('袜子整理报告（含数据清洗与异常归因）')
    report_lines.append('=' * 70)

    append_pair_section(report_lines, analysis['matched_pairs'])
    append_single_section(report_lines, analysis['single_socks'])
    append_discard_section(report_lines, analysis['discard_pairs'])
    append_conflict_section(report_lines, analysis['all_conflicts'])
    append_box_section(report_lines, analysis['box_stats'])
    append_adjustment_section(
        report_lines,
        analysis['cross_box_suggestions'],
        analysis['mixing_suggestions'],
        analysis['search_priorities'],
    )

    report_lines.append('\n' + '=' * 70)
    total_socks = len(socks)
    total_valid = len(analysis['valid_socks'])
    total_invalid = total_socks - total_valid
    total_pairs = len(analysis['matched_pairs']) + len(analysis['discard_pairs'])
    report_lines.append(f'总计：{total_socks} 只袜子（有效{total_valid}只，无效{total_invalid}只），{total_pairs} 对配对，{len(analysis["single_socks"])} 只单只')
    report_lines.append('=' * 70)

    return '\n'.join(report_lines)


def main():
    parser = argparse.ArgumentParser(description='整理袜子清单工具')
    parser.add_argument('file', help='袜子记录CSV文件路径', nargs='?', default='socks.csv')
    args = parser.parse_args()

    socks = load_socks(args.file)
    report = generate_report(socks)
    print(report)


if __name__ == '__main__':
    main()
