#!/usr/bin/env python3
"""projhub — Generate an interactive HTML project gallery from a directory of projects.

Scans a directory, detects project subdirectories by looking for common markers
(README.md, pyproject.toml, setup.py, LICENSE, tests/, etc.), extracts metadata,
and outputs a single self-contained HTML page with searchable, filterable
project cards.

Zero external dependencies. Works on Python 3.6+.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path


def detect_language(dirpath):
    """Detect primary language for a project directory."""
    lang_scores = {}
    for f in os.listdir(dirpath):
        if f.endswith('.py'):
            lang_scores['Python'] = lang_scores.get('Python', 0) + 1
        elif f.endswith('.js'):
            lang_scores['JavaScript'] = lang_scores.get('JavaScript', 0) + 1
        elif f.endswith('.ts'):
            lang_scores['TypeScript'] = lang_scores.get('TypeScript', 0) + 1
        elif f.endswith('.rs'):
            lang_scores['Rust'] = lang_scores.get('Rust', 0) + 1
        elif f.endswith('.go'):
            lang_scores['Go'] = lang_scores.get('Go', 0) + 1
        elif f.endswith('.html'):
            lang_scores['HTML'] = lang_scores.get('HTML', 0) + 1
        elif f.endswith('.java'):
            lang_scores['Java'] = lang_scores.get('Java', 0) + 1
        elif f in ('Cargo.toml',):
            lang_scores['Rust'] = lang_scores.get('Rust', 0) + 2
        elif f in ('go.mod', 'go.sum'):
            lang_scores['Go'] = lang_scores.get('Go', 0) + 2
        elif f == 'package.json':
            try:
                with open(os.path.join(dirpath, f)) as fh:
                    pkg = json.load(fh)
                # Detect build tool or framework
                deps = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}
                if any(k in deps for k in ('typescript', '@types/node')):
                    lang_scores['TypeScript'] = lang_scores.get('TypeScript', 0) + 3
                else:
                    lang_scores['JavaScript'] = lang_scores.get('JavaScript', 0) + 3
            except (json.JSONDecodeError, OSError):
                lang_scores['JavaScript'] = lang_scores.get('JavaScript', 0) + 1
    if not lang_scores:
        return 'Unknown'
    return max(lang_scores, key=lang_scores.get)


def extract_name(dirname):
    """Extract a clean project name from directory name."""
    name = dirname.replace('-', ' ').replace('_', ' ').title()
    # Clean up edge cases
    name = re.sub(r'[\t ]+', ' ', name).strip()
    return name


def extract_description(dirpath):
    """Extract project description from README or pyproject.toml."""
    # Try pyproject.toml first
    pyproject_path = os.path.join(dirpath, 'pyproject.toml')
    if os.path.isfile(pyproject_path):
        try:
            with open(pyproject_path) as f:
                content = f.read()
            m = re.search(r'description\s*=\s*"([^"]+)"', content)
            if m:
                return m.group(1)
        except OSError:
            pass

    # Try README.md first line after title
    for readme_name in ('README.md', 'README', 'Readme.md'):
        readme_path = os.path.join(dirpath, readme_name)
        if os.path.isfile(readme_path):
            try:
                with open(readme_path) as f:
                    lines = f.readlines()
                # Find first non-empty, non-title line
                for line in lines:
                    stripped = line.strip()
                    if stripped and not stripped.startswith('#') and not stripped.startswith('>'):
                        return stripped[:200]
            except OSError:
                pass

    # Try package.json
    pkg_path = os.path.join(dirpath, 'package.json')
    if os.path.isfile(pkg_path):
        try:
            with open(pkg_path) as f:
                pkg = json.load(f)
            desc = pkg.get('description', '')
            if desc:
                return desc[:200]
        except (json.JSONDecodeError, OSError):
            pass

    return ''


def has_tests(dirpath):
    """Check if project has tests."""
    test_dirs = ['tests', 'test', '__tests__']
    for td in test_dirs:
        td_path = os.path.join(dirpath, td)
        if os.path.isdir(td_path):
            files = [f for f in os.listdir(td_path) if f.endswith('.py') or f.endswith('.js') or f.endswith('.ts')]
            if files:
                return True
    # Also check for test_* files in root
    for f in os.listdir(dirpath):
        if f.startswith('test_') and (f.endswith('.py') or f.endswith('.js')):
            return True
    return False


def has_license(dirpath):
    """Check if project has a license file."""
    for f in os.listdir(dirpath):
        if f.upper().startswith('LICENSE'):
            return True
    return False


def has_readme(dirpath):
    """Check if project has a README file."""
    for f in os.listdir(dirpath):
        if f.upper().startswith('README'):
            return True
    return False


def count_files(dirpath):
    """Count project files (excluding hidden and common dirs)."""
    total = 0
    exclude_dirs = {'.git', '__pycache__', '.pytest_cache', 'node_modules', '.pingcode'}
    try:
        for root, dirs, files in os.walk(dirpath):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            total += len([f for f in files if not f.startswith('.')])
    except OSError:
        pass
    return total


def get_file_types(dirpath):
    """Get file type distribution."""
    ext_counts = {}
    exclude_dirs = {'.git', '__pycache__', '.pytest_cache', 'node_modules'}
    try:
        for root, dirs, files in os.walk(dirpath):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            for f in files:
                if f.startswith('.'):
                    continue
                ext = os.path.splitext(f)[1] or '(no ext)'
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
    except OSError:
        pass
    return ext_counts


def scan_projects(root_dir, exclude_dirs=None):
    """Scan root_dir for project subdirectories."""
    if exclude_dirs is None:
        exclude_dirs = {
            '.git', '__pycache__', '.pytest_cache', 'node_modules', '.pingcode',
            'publish', 'publish-backup', 'temp', 'temp-entry', 'temp-publish',
            'temp-society-repo', 'docs', 'tests', '.standalone-paper',
            '.round-backup-20260601T174324', 'brief', '__pycache__'
        }

    projects = []
    try:
        entries = sorted(os.listdir(root_dir))
    except OSError as e:
        print(f"Error reading directory {root_dir}: {e}", file=sys.stderr)
        return projects

    for entry in entries:
        entry_path = os.path.join(root_dir, entry)
        if entry.startswith('.') or entry in exclude_dirs:
            continue
        if not os.path.isdir(entry_path):
            continue

        # Must have at least one project marker
        markers = ['README.md', 'README', 'pyproject.toml', 'setup.py', 'package.json', 'index.html']
        if not any(os.path.isfile(os.path.join(entry_path, m)) for m in markers):
            # Check for any .py files
            py_files = [f for f in os.listdir(entry_path) if f.endswith('.py')]
            if not py_files and not os.path.isfile(os.path.join(entry_path, 'index.html')):
                continue

        proj = {
            'name': extract_name(entry),
            'dir': entry,
            'language': detect_language(entry_path),
            'description': extract_description(entry_path),
            'has_readme': has_readme(entry_path),
            'has_license': has_license(entry_path),
            'has_tests': has_tests(entry_path),
            'file_count': count_files(entry_path),
            'file_types': get_file_types(entry_path),
        }
        projects.append(proj)

    return projects


def generate_html(projects, title="Project Gallery"):
    """Generate a self-contained HTML page."""
    projects_json = json.dumps(projects, ensure_ascii=False)
    lang_counts = {}
    for p in projects:
        lang = p['language']
        lang_counts[lang] = lang_counts.get(lang, 0) + 1
    lang_summary = ', '.join(f"{k}: {v}" for k, v in sorted(lang_counts.items(), key=lambda x: -x[1]))
    total = len(projects)
    with_readme = sum(1 for p in projects if p['has_readme'])
    with_license = sum(1 for p in projects if p['has_license'])
    with_tests = sum(1 for p in projects if p['has_tests'])

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #e2e8f0; min-height: 100vh; }}
.header {{ background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); padding: 3rem 2rem 2rem; text-align: center; border-bottom: 1px solid #1e293b; }}
.header h1 {{ font-size: 2.2rem; font-weight: 700; background: linear-gradient(135deg, #60a5fa, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }}
.header p {{ color: #94a3b8; margin-top: 0.5rem; font-size: 1rem; }}
.stats {{ display: flex; gap: 2rem; justify-content: center; margin-top: 1.5rem; flex-wrap: wrap; }}
.stat {{ text-align: center; }}
.stat-num {{ font-size: 1.8rem; font-weight: 700; color: #60a5fa; }}
.stat-label {{ font-size: 0.8rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em; }}
.controls {{ background: #1e293b; padding: 1rem 2rem; display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; border-bottom: 1px solid #334155; }}
.controls input {{ flex: 1; min-width: 200px; padding: 0.6rem 1rem; border: 1px solid #334155; border-radius: 8px; background: #0f172a; color: #e2e8f0; font-size: 0.9rem; outline: none; }}
.controls input:focus {{ border-color: #60a5fa; }}
.controls select {{ padding: 0.6rem 1rem; border: 1px solid #334155; border-radius: 8px; background: #0f172a; color: #e2e8f0; font-size: 0.9rem; outline: none; cursor: pointer; }}
.controls .count {{ color: #64748b; font-size: 0.85rem; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 1.25rem; padding: 2rem; max-width: 1400px; margin: 0 auto; }}
.card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 1.25rem; transition: transform 0.15s, border-color 0.15s; cursor: default; }}
.card:hover {{ transform: translateY(-2px); border-color: #60a5fa; }}
.card-lang {{ display: inline-block; padding: 0.15rem 0.6rem; border-radius: 4px; font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 0.5rem; }}
.lang-Python {{ background: #3572A5; color: #fff; }}
.lang-JavaScript {{ background: #f7df1e; color: #000; }}
.lang-TypeScript {{ background: #3178c6; color: #fff; }}
.lang-HTML {{ background: #e34f26; color: #fff; }}
.lang-Go {{ background: #00ADD8; color: #fff; }}
.lang-Rust {{ background: #dea584; color: #000; }}
.lang-Unknown {{ background: #64748b; color: #fff; }}
.card h3 {{ font-size: 1.05rem; font-weight: 600; margin-bottom: 0.4rem; color: #f1f5f9; }}
.card .dir {{ font-size: 0.75rem; color: #64748b; font-family: 'SF Mono', Monaco, monospace; margin-bottom: 0.6rem; }}
.card .desc {{ font-size: 0.85rem; color: #94a3b8; line-height: 1.5; margin-bottom: 0.8rem; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }}
.card .desc:empty {{ display: none; }}
.badges {{ display: flex; gap: 0.5rem; flex-wrap: wrap; }}
.badge {{ padding: 0.2rem 0.55rem; border-radius: 4px; font-size: 0.7rem; font-weight: 600; }}
.badge-readme {{ background: #166534; color: #86efac; }}
.badge-license {{ background: #1e40af; color: #93c5fd; }}
.badge-tests {{ background: #7c3aed; color: #c4b5fd; }}
.badge-files {{ background: #334155; color: #94a3b8; }}
.card-footer {{ margin-top: 0.8rem; padding-top: 0.6rem; border-top: 1px solid #334155; font-size: 0.7rem; color: #475569; display: flex; gap: 1rem; flex-wrap: wrap; }}
.empty {{ text-align: center; padding: 4rem 2rem; color: #64748b; grid-column: 1 / -1; }}
.empty h3 {{ font-size: 1.2rem; margin-bottom: 0.5rem; }}
.lang-summary {{ font-size: 0.8rem; color: #64748b; margin-top: 0.3rem; }}
@media (max-width: 640px) {{
  .grid {{ grid-template-columns: 1fr; padding: 1rem; }}
  .header {{ padding: 2rem 1rem; }}
  .controls {{ padding: 0.75rem 1rem; }}
  .stats {{ gap: 1rem; }}
}}
</style>
</head>
<body>
<div class="header">
  <h1>{title}</h1>
  <p>Interactive gallery of all projects in this workspace</p>
  <div class="stats">
    <div class="stat"><div class="stat-num">{total}</div><div class="stat-label">Projects</div></div>
    <div class="stat"><div class="stat-num">{with_readme}</div><div class="stat-label">With Readme</div></div>
    <div class="stat"><div class="stat-num">{with_license}</div><div class="stat-label">Licensed</div></div>
    <div class="stat"><div class="stat-num">{with_tests}</div><div class="stat-label">With Tests</div></div>
  </div>
  <div class="lang-summary">{lang_summary}</div>
</div>
<div class="controls">
  <input type="text" id="search" placeholder="Search projects..." oninput="filterCards()">
  <select id="langFilter" onchange="filterCards()">
    <option value="">All Languages</option>
    <option value="Python">Python</option>
    <option value="JavaScript">JavaScript</option>
    <option value="TypeScript">TypeScript</option>
    <option value="HTML">HTML</option>
    <option value="Go">Go</option>
    <option value="Rust">Rust</option>
  </select>
  <select id="statusFilter" onchange="filterCards()">
    <option value="">All Status</option>
    <option value="complete">Has Readme + License</option>
    <option value="tested">Has Tests</option>
    <option value="minimal">Minimal</option>
  </select>
  <span class="count" id="count">{total} projects</span>
</div>
<div class="grid" id="grid"></div>
<script>
const projects = {projects_json};
function filterCards() {{
  const search = document.getElementById('search').value.toLowerCase();
  const lang = document.getElementById('langFilter').value;
  const status = document.getElementById('statusFilter').value;
  const filtered = projects.filter(p => {{
    if (search && !p.name.toLowerCase().includes(search) && !p.dir.toLowerCase().includes(search) && !p.description.toLowerCase().includes(search)) return false;
    if (lang && p.language !== lang) return false;
    if (status === 'complete' && !(p.has_readme && p.has_license)) return false;
    if (status === 'tested' && !p.has_tests) return false;
    if (status === 'minimal' && (p.has_readme || p.has_license)) return false;
    return true;
  }});
  document.getElementById('count').textContent = filtered.length + ' projects';
  const grid = document.getElementById('grid');
  grid.innerHTML = filtered.length ? filtered.map(p => `\
    <div class="card">\
      <span class="card-lang lang-${{p.language}}">${{p.language}}</span>\
      <h3>${{p.name}}</h3>\
      <div class="dir">${{p.dir}}/</div>\
      <div class="desc">${{p.description || ''}}</div>\
      <div class="badges">\
        ${{p.has_readme ? '<span class="badge badge-readme">README</span>' : ''}}\\n        ${{p.has_license ? '<span class="badge badge-license">LICENSE</span>' : ''}}\\n        ${{p.has_tests ? '<span class="badge badge-tests">Tests</span>' : ''}}\\n        <span class="badge badge-files">${{p.file_count}} files</span>\
      </div>\
    </div>\
  `).join('') : '<div class="empty"><h3>No projects match your filters</h3><p>Try adjusting your search or filter criteria</p></div>';
}}
filterCards();
</script>
</body>
</html>'''


def main():
    parser = argparse.ArgumentParser(description='Generate interactive HTML project gallery')
    parser.add_argument('--root', default='.', help='Root directory to scan (default: current dir)')
    parser.add_argument('--output', '-o', default='projects.html', help='Output HTML file (default: projects.html)')
    parser.add_argument('--title', default='Project Gallery', help='Page title')
    parser.add_argument('--exclude', nargs='*', default=[], help='Additional directories to exclude')
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"Error: {root} is not a directory", file=sys.stderr)
        sys.exit(1)

    projects = scan_projects(root)
    if not projects:
        print("No projects found.")
        sys.exit(0)

    html = generate_html(projects, title=args.title)
    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"Generated {args.output} with {len(projects)} projects")


if __name__ == '__main__':
    main()
