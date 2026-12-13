#!/usr/bin/env python3
"""Style check for German and English deliverables (klartext-deutsch, plain-english).

Counts pattern hits per rule and prints each with its line, warn-only (exit 0).
With --compare ORIGINAL it also lists numbers whose count differs between the two
bodies; swapped values (two prices traded places) pass unseen and need a read.
Skips YAML frontmatter, fenced code and > quotes: quoted text is never rewritten.

Usage: text_check.py --lang de|en FILE [--compare ORIGINAL]
"""
import argparse
import re
import sys
from collections import Counter

COMMON = {
    'dash as a style device': r'(?<=[^\d\s])\s[–—-]\s(?!\d)|—',
}

RULES = {
    'de': {
        'contrast frame': r'\bnicht\b(?! nur)[^.?!\n]{0,60}\bsondern\b(?! auch)|\bkeine?[nmrs]?\b[^.?!\n]{0,60}\bsondern\b|\b(?:an)?statt\b(?!\s*[.,;!?]|$)|\bbehaupten\b[^.?!\n]{0,20}\bnicht\b',
        'sentence opens with Und': r'(?:^|[.!?]\s+)Und\s',
        'stock phrase': r'Technologie allein|Frage der Menschen|alten Denkrahmen|Mensch steht im Mittelpunkt|neue Öl|Gemeinsam mehr|am Ende des Tages',
        'calque': r'\bSinn machen\b|\bmacht Sinn\b|erlebbar|(?:Problem|Thema|Herausforderung)\w* (?:zu )?adressier|\brealisier(?:en|t) ?,? dass|Mehrwert liefer|\bLearnings?\b|\bInsights?\b|\bchalleng|\bcommitt|\bproaktiv|\bImpact\b|\bin 20\d\d\b|zahlt (?:\w+ )?ein auf|euer Unterschied',
        'marketing pathos': r'revolution(?:är|ier)|\bnahtlos|ganzheitlich|Game[- ]?Changer|maßgeschneidert|spannend|innovativ|nächste[ns]? (?:Level|Stufe)',
        'capitalised euch/euer mid-sentence': r'(?<![.!?:|*]\s)(?<![*„"(»‹‚“])(?<!^)\b(?:Euch|Euer|Eure[mnrs]?)\b',
    },
    'en': {
        'contrast frame': r"\bnot\b(?! only)[^.?!\n]{0,60}\bbut\b(?! also)|\binstead of\b|\brather than\b|\bisn't about\b|\bit's not\b|,\s+not\s+\w+[.,]",
        'sentence opens with And/But': r'(?:^|[.!?]\s+)(?:And|But)\s',
        'stock phrase': r"Technology alone|culture eats|fast-paced world|at the end of the day|the future is (?:now|here)|people are (?:at )?the heart|it's worth noting|here's the thing|let's dive in|in conclusion",
        'ai lexicon': r'\bdelv|\bleverag|\bseamless|\brobust\b|\bunlock|\bempower|\blandscape\b|game[- ]changer|cutting-edge|\btapestry|\btestament\b|\bpivotal\b|\belevat|\bstreamlin|\bholistic|\bsynerg',
        'germanism': r'\bactual(?:ly)? (?:state|situation|version|status)|\bsince \d+ (?:years|months|weeks|days)|\binformations\b|\badvices\b|\bmake a (?:photo|picture)\b|\bon the other side\b|\bconsequent\b(?! on| upon)',
    },
}


def body_lines(text):
    lines = text.split('\n')
    start = 0
    if lines and lines[0].strip() == '---':
        for i in range(1, len(lines)):
            if lines[i].strip() == '---':
                start = i + 1
                break
    fenced = False
    for n, line in enumerate(lines[start:], start + 1):
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith('>'):
            continue
        yield n, line
    if fenced:
        print('warning: unclosed code fence, the lines after it were skipped', file=sys.stderr)


ABBR = re.compile(r'(?:\d|\b(?:MwSt|bzw|usw|etc|ca|Nr|vgl|z\. ?B|d\. ?h|e\.g|i\.e|vs|approx))\.$')


def sentences(text):
    out = []
    for chunk in re.split(r'(?<=[.!?])\s+', text.strip()):
        if out and ABBR.search(out[-1]):
            out[-1] += ' ' + chunk   # "14. Dezember", "MwSt. Reise" are one sentence
        else:
            out.append(chunk)
    return out


def short_sentences(line):
    # A bold lead label ("**Tempo.** Der Vertrieb …") is a label, not a staccato sentence.
    plain = re.sub(r'^\s*(?:[-+*]|\d+\.)?\s*\*\*[^*]+[.:]\*\*', '', line)
    plain = re.sub(r'[*_`#|]', ' ', plain)
    plain = re.sub(r'^\s*(?:[-+]|\d+\.)\s+', '', plain)
    for s in sentences(plain):
        words = re.findall(r'\w[\w-]*', s)
        if 0 < len(words) <= 3 and s.rstrip().endswith(('.', '!')) and not re.match(r'^[\d\s.,€%]+$', s):
            yield s.strip()


NUM = re.compile(r'\d+(?:[.,]\d+)*')


def numbers(text):
    return Counter(NUM.findall('\n'.join(line for _, line in body_lines(text))))


def read(path):
    return open(path, encoding='utf-8-sig', errors='replace').read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', choices=['de', 'en'], required=True)
    ap.add_argument('file')
    ap.add_argument('--compare')
    a = ap.parse_args()
    text = read(a.file)
    rules = dict(RULES[a.lang], **COMMON)
    hits = {name: [] for name in list(rules) + ['short sentence (<= 3 words)']}
    for n, line in body_lines(text):
        line = line.replace('’', "'")
        for name, pat in rules.items():
            flags = 0 if name.startswith(('capitalised', 'sentence opens')) else re.IGNORECASE
            subject = re.sub(r'^[\s*#|>+-]*', '', line) if name.startswith('capitalised') else line
            for m in re.finditer(pat, subject, flags):
                hits[name].append(f'{n}: …{subject[max(0, m.start() - 30):m.end() + 30].strip()}…')
        for s in short_sentences(line):
            hits['short sentence (<= 3 words)'].append(f'{n}: {s}')
    total = 0
    for name, found in hits.items():
        total += len(found)
        print(f'{name}: {len(found)}')
        for h in found:
            print(f'  {h}')
    print(f'total: {total}')
    if a.compare:
        orig, new = numbers(read(a.compare)), numbers(text)
        lost = sorted((orig - new).elements())
        added = sorted((new - orig).elements())
        print(f'numbers missing vs original: {lost or "none"}')
        print(f'numbers added vs original: {added or "none"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
