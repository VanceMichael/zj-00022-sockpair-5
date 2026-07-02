#!/usr/bin/env python3

import csv
import argparse
from collections import defaultdict


def load_socks(filepath):
    socks = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            socks.append({
                '颜色': row['颜色'],
                '尺码': int(row['尺码']),
                '花纹': row['花纹'],
                '左右脚标记': row['左右脚标记'],
                '磨损程度': int(row['磨损程度']),
                '所在收纳盒': row['所在收纳盒']
            })
    return socks


def group_socks(socks):
    groups = defaultdict(list)
    for sock in socks:
        key = (sock['颜色'], sock['尺码'], sock['花纹'])
        groups[key].append(sock)
    return groups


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
    
    min_pairs = min(len(l_socks), len(r_socks))
    for i in range(min_pairs):
        l = l_socks[i]
        r = r_socks[i]
        wear_diff = abs(l['磨损程度'] - r['磨损程度'])
        pair_info = {
            'l': l,
            'r': r,
            'wear_diff': wear_diff,
            'issue': None
        }
        if wear_diff >= 2:
            pair_info['issue'] = '磨损差异大'
            result['discard_suggestions'].append(pair_info)
        result['pairs'].append(pair_info)
    
    if len(l_socks) > len(r_socks):
        for sock in l_socks[len(r_socks):]:
            result['single'].append({'sock': sock, 'reason': '缺右脚'})
    
    if len(r_socks) > len(l_socks):
        for sock in r_socks[len(l_socks):]:
            result['single'].append({'sock': sock, 'reason': '缺左脚'})
    
    if len(l_socks) > 0 and len(r_socks) == 0:
        result['conflicts'].append({'type': '左右脚冲突', 'detail': f'{key} 全部是左脚，共{len(l_socks)}只'})
    
    if len(r_socks) > 0 and len(l_socks) == 0:
        result['conflicts'].append({'type': '左右脚冲突', 'detail': f'{key} 全部是右脚，共{len(r_socks)}只'})
    
    if len(l_socks) > min_pairs + 1 or len(r_socks) > min_pairs + 1:
        result['conflicts'].append({'type': '重复登记', 'detail': f'{key} 数量异常：左脚{len(l_socks)}只，右脚{len(r_socks)}只'})
    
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


def generate_report(socks):
    groups = group_socks(socks)
    all_results = [analyze_group(key, socks) for key, socks in groups.items()]
    
    matched_pairs = []
    single_socks = []
    discard_pairs = []
    all_conflicts = []
    
    for result in all_results:
        for pair in result['pairs']:
            if pair['issue']:
                discard_pairs.append(pair)
            else:
                matched_pairs.append(pair)
        single_socks.extend(result['single'])
        all_conflicts.extend(result['conflicts'])
    
    box_stats = get_box_stats(socks)
    
    report_lines = []
    report_lines.append('=' * 60)
    report_lines.append('袜子整理报告')
    report_lines.append('=' * 60)
    
    report_lines.append('\n【一、可配对清单】')
    report_lines.append(f'共 {len(matched_pairs)} 对可配对')
    report_lines.append('-' * 40)
    for i, pair in enumerate(matched_pairs, 1):
        l = pair['l']
        r = pair['r']
        report_lines.append(f'{i}. {l["颜色"]} {l["尺码"]}码 {l["花纹"]} | 左脚({l["所在收纳盒"]} 磨损{l["磨损程度"]}) | 右脚({r["所在收纳盒"]} 磨损{r["磨损程度"]})')
    
    report_lines.append('\n【二、待寻找清单】')
    report_lines.append(f'共 {len(single_socks)} 只单只')
    report_lines.append('-' * 40)
    for i, single in enumerate(single_socks, 1):
        sock = single['sock']
        report_lines.append(f'{i}. {sock["颜色"]} {sock["尺码"]}码 {sock["花纹"]} | {sock["左右脚标记"]}脚 | {single["reason"]} | 位置：{sock["所在收纳盒"]}')
    
    report_lines.append('\n【三、建议丢弃清单】')
    report_lines.append(f'共 {len(discard_pairs)} 对建议丢弃')
    report_lines.append('-' * 40)
    for i, pair in enumerate(discard_pairs, 1):
        l = pair['l']
        r = pair['r']
        report_lines.append(f'{i}. {l["颜色"]} {l["尺码"]}码 {l["花纹"]} | 磨损差异({l["磨损程度"]} vs {r["磨损程度"]}) | 建议丢弃')
    
    report_lines.append('\n【四、异常情况提示】')
    report_lines.append(f'共 {len(all_conflicts)} 条异常')
    report_lines.append('-' * 40)
    for i, conflict in enumerate(all_conflicts, 1):
        report_lines.append(f'{i}. [{conflict["type"]}] {conflict["detail"]}')
    
    report_lines.append('\n【五、收纳盒统计】')
    report_lines.append('-' * 40)
    for box, stats in box_stats.items():
        balance = stats['l'] - stats['r']
        balance_str = f'（{balance:+d}）' if balance != 0 else ''
        report_lines.append(f'{box}: 共{stats["total"]}只 | 左脚{stats["l"]}只 | 右脚{stats["r"]}只 {balance_str}')
    
    report_lines.append('\n' + '=' * 60)
    total_socks = len(socks)
    total_pairs = len(matched_pairs) + len(discard_pairs)
    report_lines.append(f'总计：{total_socks} 只袜子，{total_pairs} 对配对，{len(single_socks)} 只单只')
    report_lines.append('=' * 60)
    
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