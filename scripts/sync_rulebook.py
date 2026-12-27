#!/usr/bin/env python3
"""Synchronize SKILL.md rule tables with RULES dict from analyze.py."""
import sys
import os
import re
from analyze import RULES

FAMILIES = ['FOLIA', 'ARCH', 'PERF', 'GUI', 'COLOR', 'SEC', 'STAB']

def get_family(id_str):
    for fam in FAMILIES:
        if id_str.startswith(fam):
            return fam
    return None

def main():
    check_mode = '--check' in sys.argv
    
    skillcraft_dir = 'skills/skillcraft'
    root_skill_path = 'SKILL.md'
    skillcraft_skill_path = os.path.join(skillcraft_dir, 'SKILL.md')
    
    root_skill_content = open(root_skill_path).read()
    skillcraft_content = open(skillcraft_skill_path).read()
    
    # Find existing family sections and their rule IDs
    root_families = {}
    skillcraft_families = {}
    
    for fam in FAMILIES:
        start = f'<!-- RULEBOOK:{fam}:START -->'
        end = f'<!-- RULEBOOK:{fam}:END -->'
        root_match = re.search(re.escape(start) + r'\n(.*?)\n' + re.escape(end), root_skill_content, re.DOTALL)
        sc_match = re.search(re.escape(start) + r'\n(.*?)\n' + re.escape(end), skillcraft_content, re.DOTALL)
        if root_match:
            root_families[fam] = root_match.group(1).strip()
        if sc_match:
            skillcraft_families[fam] = sc_match.group(1).strip()
    
    # Determine what needs updating
    changes = {'root': [], 'skillcraft': []}
    
    for fam in FAMILIES:
        # Get rules for this family
        fam_rules = {k: v for k, v in RULES.items() if get_family(k) == fam}
        
        # Generate new table
        new_table = generate_markdown_table(fam_rules)
        new_wrapped = wrap_with_markers(new_table, fam)
        
        # Get current content
        current_root = root_families.get(fam, '')
        current_sc = skillcraft_families.get(fam, '')
        
        # Compare and record
        if current_root != new_table:
            changes['root'].append(fam)
        if current_sc != new_table:
            changes['skillcraft'].append(fam)
    
    if check_mode:
        if changes['root'] or changes['skillcraft']:
            print("Changes needed:")
            for f in changes['root']:
                print(f"  root SKILL.md: {f}")
            for f in changes['skillcraft']:
                print(f"  skills/skillcraft/SKILL.md: {f}")
            return 1
        else:
            print("No changes needed.")
            return 0
    
    # Apply changes
    if changes['root']:
        for fam in changes['root']:
            start = f'<!-- RULEBOOK:{fam}:START -->'
            end = f'<!-- RULEBOOK:{fam}:END -->'
            new_table = generate_markdown_table(
                {k: v for k, v in RULES.items() if get_family(k) == fam}
            )
            new_wrapped = wrap_with_markers(new_table, fam)
            content = root_skill_content.replace(
                f'{start}\n' + re.escape(fam) + '\n' + end,
                new_wrapped
            )
            open(root_skill_path, 'w').write(content)
    
    if changes['skillcraft']:
        for fam in changes['skillcraft']:
            start = f'<!-- RULEBOOK:{fam}:START -->'
            end = f'<!-- RULEBOOK:{fam}:END -->'
            new_table = generate_markdown_table(
                {k: v for k, v in RULES.items() if get_family(k) == fam}
            )
            new_wrapped = wrap_with_markers(new_table, fam)
            content = skillcraft_content.replace(
                f'{start}\n' + re.escape(fam) + '\n' + end,
                new_wrapped
            )
            open(skillcraft_skill_path, 'w').write(content)
    
    print(f"Sync complete. Root updated: {bool(changes['root'])}, Skillcraft updated: {bool(changes['skillcraft'])}")

def generate_markdown_table(rules_dict):
    lines = []
    lines.append('| ID | severity | title | detection/fix summary | [A]/[M] |')
    lines.append('|----|----------|-------|----------------------|---------|')
    for rid in sorted(rules_dict.keys(), key=lambda x: int(x.split('_')[-1])):
        r = rules_dict[rid]
        severity = r.get('severity', 'INFO')
        title = r.get('title', rid)
        detection = r.get('detection_summary', '')
        fix = r.get('fix_summary', '')
        summary = f"{detection} {fix}".strip()
        mode = r.get('mode', 'A')
        lines.append(f'| {rid} | {severity} | {title} | {summary} | [{mode}] |')
    return '\n'.join(lines)

def wrap_with_markers(content, family):
    start_marker = f'<!-- RULEBOOK:{family}:START -->'
    end_marker = f'<!-- RULEBOOK:{family}:END -->'
    return f'{start_marker}\n{content}\n{end_marker}\n'

if __name__ == '__main__':
    main()