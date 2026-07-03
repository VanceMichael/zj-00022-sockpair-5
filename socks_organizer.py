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


def normalize_sock(sock):
    raw = {
        '颜色': sock['颜色'],
        '尺码': sock['尺码'],
        '花纹': sock['花纹'],
        '左右脚标记': sock['左右脚标记'],
        '磨损程度': sock['磨损程度'],
        '所在收纳盒': sock['所在收纳盒'],
    }
    
    color = sock['颜色'].strip() if sock['颜色'] else ''
    
    size_raw = sock['尺码'].strip() if sock['尺码'] else ''
    size_lower = size_raw.lower()
    size = SIZE_ALIASES.get(size_lower, size_lower)
    
    pattern_raw = sock['花纹'].strip() if sock['花纹'] else ''
    pattern = PATTERN_ALIASES.get(pattern_raw, pattern_raw)
    pattern = PATTERN_ALIASES.get(pattern, pattern)
    
    lr_raw = sock['左右脚标记'].strip().upper() if sock['左右脚标记'] else ''
    lr = lr_raw if lr_raw in ('L', 'R') else lr_raw
    
    wear_raw = sock['磨损程度']
    try:
        wear = int(wear_raw) if wear_raw.strip() else None
    except ValueError:
        wear = None
    
    box = sock['所在收纳盒'].strip() if sock['所在收纳盒'] else ''
    
    return {
        '行号': sock['行号'],
        '颜色': color,
        '尺码': size,
        '花纹': pattern,
        '左右脚标记': lr,
        '磨损程度': wear,
        '所在收纳盒': box,
        'used': False,
        '_raw': raw,
        '_normalized': {
            '颜色': color != raw['颜色'],
            '尺码': size != size_raw,
            '花纹': pattern != raw['花纹'],
            '左右脚标记': lr != raw['左右脚标记'],
            '磨损程度': wear != wear_raw if wear_raw else False,
            '所在收纳盒': box != raw['所在收纳盒'],
        }
    }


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
                'used': False
            })
    return socks


def validate_hard_conflicts(socks):
    conflicts = []
    
    for sock in socks:
        if sock['左右脚标记'] not in ('L', 'R'):
            conflicts.append({
                'type': '左右脚标记非法',
                'detail': f'行号({sock["行号"]}) 左右脚标记值为"{sock["_raw"]["左右脚标记"]}"，无法识别',
                'socks': [sock],
                'row_nums': [sock['行号']]
            })
        
        if sock['磨损程度'] is None:
            conflicts.append({
                'type': '磨损程度非法',
                'detail': f'行号({sock["行号"]}) 磨损程度值为"{sock["_raw"]["磨损程度"]}"，无法解析为数字',
                'socks': [sock],
                'row_nums': [sock['行号']]
            })
        
        if not sock['颜色']:
            conflicts.append({
                'type': '颜色缺失',
                'detail': f'行号({sock["行号"]}) 颜色字段为空',
                'socks': [sock],
                'row_nums': [sock['行号']]
            })
        
        if not sock['尺码']:
            conflicts.append({
                'type': '尺码缺失',
                'detail': f'行号({sock["行号"]}) 尺码字段为空',
                'socks': [sock],
                'row_nums': [sock['行号']]
            })
        
        if not sock['花纹']:
            conflicts.append({
                'type': '花纹缺失',
                'detail': f'行号({sock["行号"]}) 花纹字段为空',
                'socks': [sock],
                'row_nums': [sock['行号']]
            })
    
    groups = defaultdict(lambda: {'L': [], 'R': []})
    for sock in socks:
        if sock['左右脚标记'] in ('L', 'R'):
            key = (sock['颜色'], sock['尺码'], sock['花纹'])
            groups[key][sock['左右脚标记']].append(sock)
    
    for key, sides in groups.items():
        for side, sock_list in sides.items():
            if len(sock_list) >= 2:
                boxes = set(s['所在收纳盒'] for s in sock_list)
                if len(boxes) > 1:
                    box_info = ', '.join(f'{b}(行号{",".join(str(s["行号"]) for s in sock_list if s["所在收纳盒"] == b)})' for b in boxes)
                    conflicts.append({
                        'type': '盒号冲突',
                        'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(sock_list)}只{side}脚，分布在多个收纳盒：{box_info}',
                        'socks': sock_list,
                        'row_nums': [s['行号'] for s in sock_list]
                    })
    
    return conflicts


def group_socks(socks):
    groups = defaultdict(list)
    for sock in socks:
        key = (sock['颜色'], sock['尺码'], sock['花纹'])
        groups[key].append(sock)
    return groups


def greedy_match(l_socks, r_socks):
    pairs = []
    used_r = set()
    
    l_sorted = sorted(l_socks, key=lambda x: x['磨损程度'])
    
    for l_sock in l_sorted:
        best_match = None
        best_diff = float('inf')
        
        for i, r_sock in enumerate(r_socks):
            if i in used_r:
                continue
            wear_diff = abs(l_sock['磨损程度'] - r_sock['磨损程度'])
            if wear_diff < best_diff:
                best_diff = wear_diff
                best_match = i
        
        if best_match is not None:
            used_r.add(best_match)
            r_sock = r_socks[best_match]
            
            reasons = []
            if l_sock['_normalized']['颜色']:
                reasons.append(f'颜色清洗: "{l_sock["_raw"]["颜色"]}"→"{l_sock["颜色"]}"')
            if l_sock['_normalized']['尺码']:
                reasons.append(f'尺码清洗: "{l_sock["_raw"]["尺码"]}"→"{l_sock["尺码"]}"')
            if l_sock['_normalized']['花纹']:
                reasons.append(f'花纹清洗: "{l_sock["_raw"]["花纹"]}"→"{l_sock["花纹"]}"')
            if l_sock['_normalized']['左右脚标记']:
                reasons.append(f'左右脚清洗: "{l_sock["_raw"]["左右脚标记"]}"→"{l_sock["左右脚标记"]}"')
            if r_sock['_normalized']['颜色']:
                reasons.append(f'右脚颜色清洗: "{r_sock["_raw"]["颜色"]}"→"{r_sock["颜色"]}"')
            if r_sock['_normalized']['尺码']:
                reasons.append(f'右脚尺码清洗: "{r_sock["_raw"]["尺码"]}"→"{r_sock["尺码"]}"')
            if r_sock['_normalized']['花纹']:
                reasons.append(f'右脚花纹清洗: "{r_sock["_raw"]["花纹"]}"→"{r_sock["花纹"]}"')
            if r_sock['_normalized']['左右脚标记']:
                reasons.append(f'右脚左右脚清洗: "{r_sock["_raw"]["左右脚标记"]}"→"{r_sock["左右脚标记"]}"')
            
            if best_diff == 0:
                reasons.append('磨损程度相同')
            elif best_diff == 1:
                reasons.append(f'磨损差异较小({l_sock["磨损程度"]} vs {r_sock["磨损程度"]})')
            elif best_diff >= 3:
                reasons.append(f'磨损差异较大({l_sock["磨损程度"]} vs {r_sock["磨损程度"]})')
            else:
                reasons.append(f'磨损差异({l_sock["磨损程度"]} vs {r_sock["磨损程度"]})')
            
            pair_reason = '; '.join(reasons) if reasons else '颜色、尺码、花纹完全匹配'
            
            pairs.append({
                'l': l_sock,
                'r': r_sock,
                'wear_diff': best_diff,
                'issue': '磨损差异大' if best_diff >= 3 else None,
                'pair_reason': pair_reason
            })
            l_sock['used'] = True
            r_sock['used'] = True
    
    return pairs


def analyze_group(key, socks):
    l_socks = [s for s in socks if s['左右脚标记'] == 'L']
    r_socks = [s for s in socks if s['左右脚标记'] == 'R']
    
    result = {
        'key': key,
        'total': len(socks),
        'l_count': len(l_socks),
        'r_count': len(r_socks),
        'l_socks': l_socks,
        'r_socks': r_socks,
        'pairs': [],
        'single': [],
        'conflicts': [],
        'discard_suggestions': []
    }
    
    pairs = greedy_match(l_socks, r_socks)
    result['pairs'] = pairs
    
    for pair in pairs:
        if pair['issue']:
            result['discard_suggestions'].append(pair)
    
    unpaired_l = [s for s in l_socks if not s['used']]
    unpaired_r = [s for s in r_socks if not s['used']]
    
    for sock in unpaired_l:
        reasons = ['缺右脚']
        if sock['_normalized']['颜色']:
            reasons.append(f'颜色清洗: "{sock["_raw"]["颜色"]}"→"{sock["颜色"]}"')
        if sock['_normalized']['尺码']:
            reasons.append(f'尺码清洗: "{sock["_raw"]["尺码"]}"→"{sock["尺码"]}"')
        if sock['_normalized']['花纹']:
            reasons.append(f'花纹清洗: "{sock["_raw"]["花纹"]}"→"{sock["花纹"]}"')
        result['single'].append({'sock': sock, 'reason': '; '.join(reasons)})
    
    for sock in unpaired_r:
        reasons = ['缺左脚']
        if sock['_normalized']['颜色']:
            reasons.append(f'颜色清洗: "{sock["_raw"]["颜色"]}"→"{sock["颜色"]}"')
        if sock['_normalized']['尺码']:
            reasons.append(f'尺码清洗: "{sock["_raw"]["尺码"]}"→"{sock["尺码"]}"')
        if sock['_normalized']['花纹']:
            reasons.append(f'花纹清洗: "{sock["_raw"]["花纹"]}"→"{sock["花纹"]}"')
        result['single'].append({'sock': sock, 'reason': '; '.join(reasons)})
    
    has_multi_conflict = False
    
    if len(unpaired_l) >= 2:
        boxes = set(s['所在收纳盒'] for s in unpaired_l)
        if len(boxes) > 1:
            box_info = ', '.join(f'{b}(行号{",".join(str(s["行号"]) for s in unpaired_l if s["所在收纳盒"] == b)})' for b in boxes)
            result['conflicts'].append({
                'type': '重复登记',
                'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(unpaired_l)}只左脚未配对，分布在多个收纳盒：{box_info}'
            })
            has_multi_conflict = True
        else:
            row_nums = ', '.join(str(s['行号']) for s in unpaired_l)
            result['conflicts'].append({
                'type': '同款多只',
                'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(unpaired_l)}只左脚未配对，行号({row_nums})'
            })
            has_multi_conflict = True
    
    if len(unpaired_r) >= 2:
        boxes = set(s['所在收纳盒'] for s in unpaired_r)
        if len(boxes) > 1:
            box_info = ', '.join(f'{b}(行号{",".join(str(s["行号"]) for s in unpaired_r if s["所在收纳盒"] == b)})' for b in boxes)
            result['conflicts'].append({
                'type': '重复登记',
                'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(unpaired_r)}只右脚未配对，分布在多个收纳盒：{box_info}'
            })
            has_multi_conflict = True
        else:
            row_nums = ', '.join(str(s['行号']) for s in unpaired_r)
            result['conflicts'].append({
                'type': '同款多只',
                'detail': f'{key[0]} {key[1]}码 {key[2]} 有{len(unpaired_r)}只右脚未配对，行号({row_nums})'
            })
            has_multi_conflict = True
    
    if not has_multi_conflict:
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
    
    return result


def get_box_stats(socks):
    stats = defaultdict(lambda: {'total': 0, 'l': 0, 'r': 0})
    for sock in socks:
        box = sock['所在收纳盒']
        stats[box]['total'] += 1
        if sock['左右脚标记'] == 'L':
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
        box = sock['所在收纳盒']
        key = (sock['颜色'], sock['尺码'], sock['花纹'])
        box_groups[box][key].append(sock)
    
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
        
        if sock['磨损程度'] <= 2:
            priority_score += 10
        elif sock['磨损程度'] <= 3:
            priority_score += 5
        
        priority_score += (5 - sock['磨损程度'])
        
        priorities.append({
            'sock': sock,
            'reason': single['reason'],
            'priority': priority_score,
            'priority_label': '高' if priority_score >= 12 else '中' if priority_score >= 8 else '低'
        })
    
    priorities.sort(key=lambda x: x['priority'], reverse=True)
    return priorities


def generate_report(socks):
    normalized_socks = [normalize_sock(s) for s in socks]
    
    hard_conflicts = validate_hard_conflicts(normalized_socks)
    
    valid_socks = [s for s in normalized_socks if s['左右脚标记'] in ('L', 'R') and s['磨损程度'] is not None]
    
    groups = group_socks(valid_socks)
    all_results = [analyze_group(key, group_socks) for key, group_socks in groups.items()]
    
    matched_pairs = []
    single_socks = []
    discard_pairs = []
    all_conflicts = []
    
    all_conflicts.extend(hard_conflicts)
    
    used_socks = set()
    
    for result in all_results:
        for pair in result['pairs']:
            if pair['issue']:
                discard_pairs.append(pair)
                used_socks.add(pair['l']['行号'])
                used_socks.add(pair['r']['行号'])
            else:
                matched_pairs.append(pair)
                used_socks.add(pair['l']['行号'])
                used_socks.add(pair['r']['行号'])
        
        for single in result['single']:
            if single['sock']['行号'] not in used_socks:
                single_socks.append(single)
                used_socks.add(single['sock']['行号'])
        
        all_conflicts.extend(result['conflicts'])
    
    box_stats = get_box_stats(normalized_socks)
    cross_box_suggestions = find_cross_box_pairs(all_results)
    mixing_suggestions = find_mixing_groups(normalized_socks)
    search_priorities = find_search_priorities(single_socks)
    
    report_lines = []
    report_lines.append('=' * 70)
    report_lines.append('袜子整理报告（含数据清洗与异常归因）')
    report_lines.append('=' * 70)
    
    report_lines.append('\n【一、可配对清单】')
    report_lines.append(f'共 {len(matched_pairs)} 对可配对')
    report_lines.append('-' * 50)
    for i, pair in enumerate(matched_pairs, 1):
        l = pair['l']
        r = pair['r']
        report_lines.append(f'{i}. {l["颜色"]} {l["尺码"]}码 {l["花纹"]}')
        report_lines.append(f'   ├── 左脚: {l["所在收纳盒"]} | 磨损{l["磨损程度"]} | 行号({l["行号"]})')
        report_lines.append(f'   └── 右脚: {r["所在收纳盒"]} | 磨损{r["磨损程度"]} | 行号({r["行号"]})')
        report_lines.append(f'   → 配对原因: {pair["pair_reason"]}')
    
    report_lines.append('\n【二、待寻找清单】')
    report_lines.append(f'共 {len(single_socks)} 只单只')
    report_lines.append('-' * 50)
    for i, single in enumerate(single_socks, 1):
        sock = single['sock']
        report_lines.append(f'{i}. {sock["颜色"]} {sock["尺码"]}码 {sock["花纹"]} | {sock["左右脚标记"]}脚')
        report_lines.append(f'   ├── 位置: {sock["所在收纳盒"]} | 磨损: {sock["磨损程度"]} | 行号({sock["行号"]})')
        report_lines.append(f'   → 遗留原因: {single["reason"]}')
    
    report_lines.append('\n【三、建议丢弃清单】')
    report_lines.append(f'共 {len(discard_pairs)} 对建议丢弃')
    report_lines.append('-' * 50)
    for i, pair in enumerate(discard_pairs, 1):
        l = pair['l']
        r = pair['r']
        report_lines.append(f'{i}. {l["颜色"]} {l["尺码"]}码 {l["花纹"]}')
        report_lines.append(f'   ├── 左脚: {l["所在收纳盒"]} | 磨损{l["磨损程度"]} | 行号({l["行号"]})')
        report_lines.append(f'   └── 右脚: {r["所在收纳盒"]} | 磨损{r["磨损程度"]} | 行号({r["行号"]})')
        report_lines.append(f'   → 丢弃原因: {pair["pair_reason"]}')
    
    report_lines.append('\n【四、异常情况提示】')
    report_lines.append(f'共 {len(all_conflicts)} 条异常')
    report_lines.append('-' * 50)
    for i, conflict in enumerate(all_conflicts, 1):
        report_lines.append(f'{i}. [{conflict["type"]}] {conflict["detail"]}')
    
    report_lines.append('\n【五、收纳盒统计】')
    report_lines.append('-' * 50)
    for box, stats in box_stats.items():
        balance = stats['l'] - stats['r']
        balance_str = f'（{balance:+d}）' if balance != 0 else ''
        report_lines.append(f'{box}: 共{stats["total"]}只 | 左脚{stats["l"]}只 | 右脚{stats["r"]}只 {balance_str}')
    
    report_lines.append('\n【六、收纳调整建议】')
    report_lines.append('-' * 50)
    
    report_lines.append('\n◆ 跨盒移动建议：')
    if cross_box_suggestions:
        for i, suggestion in enumerate(cross_box_suggestions, 1):
            report_lines.append(f'{i}. [{suggestion["颜色"]} {suggestion["尺码"]}码 {suggestion["花纹"]}] 将{suggestion["from_box"]}的{suggestion["l_sock"]["左右脚标记"]}脚移至{suggestion["to_box"]}')
            report_lines.append(f'   → 原因：{suggestion["reason"]}')
            report_lines.append(f'   → 涉及行号：({suggestion["l_sock"]["行号"]},{suggestion["r_sock"]["行号"]})')
    else:
        report_lines.append('   无跨盒配对情况')
    
    report_lines.append('\n◆ 同款多双混放建议：')
    if mixing_suggestions:
        for i, suggestion in enumerate(mixing_suggestions, 1):
            report_lines.append(f'{i}. [{suggestion["颜色"]} {suggestion["尺码"]}码 {suggestion["花纹"]}] 在{suggestion["box"]}中有{suggestion["sock_count"]}只')
            report_lines.append(f'   → 原因：{suggestion["reason"]}')
            row_nums = ', '.join(str(s['行号']) for s in suggestion['socks'])
            report_lines.append(f'   → 涉及行号：({row_nums})')
    else:
        report_lines.append('   无同款多双混放情况')
    
    report_lines.append('\n◆ 待寻找优先级：')
    if search_priorities:
        for i, priority in enumerate(search_priorities, 1):
            sock = priority['sock']
            report_lines.append(f'{i}. [{priority["priority_label"]}] {sock["颜色"]} {sock["尺码"]}码 {sock["花纹"]} | {sock["左右脚标记"]}脚')
            report_lines.append(f'   → 位置：{sock["所在收纳盒"]} | 磨损：{sock["磨损程度"]} | 行号({sock["行号"]})')
            report_lines.append(f'   → 原因：{priority["reason"]}')
    else:
        report_lines.append('   无待寻找单只袜子')
    
    report_lines.append('\n' + '=' * 70)
    total_socks = len(socks)
    total_valid = len(valid_socks)
    total_invalid = total_socks - total_valid
    total_pairs = len(matched_pairs) + len(discard_pairs)
    report_lines.append(f'总计：{total_socks} 只袜子（有效{total_valid}只，无效{total_invalid}只），{total_pairs} 对配对，{len(single_socks)} 只单只')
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
