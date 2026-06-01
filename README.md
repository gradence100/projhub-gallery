# projhub

**Interactive HTML project gallery generator.**

Point it at a directory full of projects, get a beautiful, searchable,
filterable HTML gallery page. Zero dependencies, works on Python 3.6+.

## Why

When you have 30+ projects in a workspace, it's hard to see everything at a glance.
`projhub` scans subdirectories, detects project markers (README, pyproject.toml,
package.json, etc.), extracts descriptions and metadata, and generates a single
self-contained HTML page with:

- **Live search** — type to filter projects by name, directory, or description
- **Language filter** — filter by Python, JavaScript, TypeScript, HTML, Go, Rust
- **Status filter** — show only complete (README + LICENSE) or tested projects
- **Stats overview** — total projects, with README, with LICENSE, with tests
- **File badges** — at-a-glance indicators for README, LICENSE, tests, file count
- **Dark theme** — easy on the eyes, works in any modern browser

## Usage

```bash
# Basic: scan current directory, output to projects.html
python3 projhub.py

# Scan a specific directory
python3 projhub.py --root /path/to/projects

# Custom output and title
python3 projhub.py --root . --output gallery.html --title "My Projects"
```

## Output

A single `projects.html` file — no server, no build step, no dependencies.
Open it in any browser and start browsing.

## Tests

```bash
cd projhub && python3 -m pytest tests/ -v
```

## Project Structure

```
projhub/
  projhub.py    # Core scanner + HTML generator
  tests/        # Test suite
  README.md     # This file
  LICENSE       # MIT
  pyproject.toml # Package metadata
```

## License

MIT
