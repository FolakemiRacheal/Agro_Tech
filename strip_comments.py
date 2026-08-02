#!/usr/bin/env python3
"""Strip all comments from project files."""
import re
import os
from pathlib import Path

BASE = Path(r"C:\Users\USER\Desktop\agri\app")

FILES = [
    # Python files
    BASE / ".pre-commit-config.yaml",
    BASE / "app" / "asgi.py",
    BASE / "app" / "celery.py",
    BASE / "app" / "settings.py",
    BASE / "app" / "urls.py",
    BASE / "app" / "wsgi.py",
    BASE / "docker-compose.deploy.yml",
    BASE / "docker-compose.yml",
    BASE / "docker" / "setup" / "build-wheel.sh",
    BASE / "docker" / "setup" / "cleanup.sh",
    BASE / "docker" / "setup" / "setup-psql.sh",
    BASE / "docker" / "setup" / "setup.sh",
    BASE / "Dockerfile",
    BASE / "entrypoint.sh",
    BASE / "farms" / "admin.py",
    BASE / "farms" / "migrations" / "0001_initial.py",
    BASE / "farms" / "migrations" / "0002_initial.py",
    BASE / "farms" / "models.py",
    BASE / "farms" / "serializers.py",
    BASE / "farms" / "tests.py",
    BASE / "farms" / "urls.py",
    BASE / "farms" / "views.py",
    BASE / "logistics" / "admin.py",
    BASE / "logistics" / "migrations" / "0001_initial.py",
    BASE / "logistics" / "migrations" / "0002_initial.py",
    BASE / "logistics" / "models.py",
    BASE / "logistics" / "serializers.py",
    BASE / "logistics" / "tests.py",
    BASE / "logistics" / "urls.py",
    BASE / "logistics" / "views.py",
    BASE / "manage.py",
    BASE / "scripts" / "secrets.sh",
    BASE / "ums" / "admin.py",
    BASE / "ums" / "migrations" / "0001_initial.py",
    BASE / "ums" / "models.py",
    BASE / "ums" / "serializers.py",
    BASE / "ums" / "tests.py",
    BASE / "ums" / "urls.py",
    BASE / "ums" / "views.py",
]


def strip_python_comments(content: str) -> str:
    """Remove # comments and docstrings from Python source."""
    lines = content.splitlines(keepends=True)
    result = []
    in_docstring = False
    docstring_char = None
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        
        # Handle docstrings (triple-quoted strings)
        if not in_docstring:
            # Check if this line starts a triple-quoted string
            for quote in ['"""', "'''"]:
                if quote in stripped:
                    # Find the quote position
                    pos = stripped.find(quote)
                    before = stripped[:pos]
                    after = stripped[pos + 3:]
                    
                    # Check if it's a standalone docstring (possibly with whitespace)
                    if before.strip() == '' or before.strip().startswith('='):
                        # Could be a docstring start
                        # Check if it closes on the same line
                        if quote in after:
                            # Closes on same line - skip it
                            result.append('\n')
                            i += 1
                            continue
                        else:
                            # Multi-line docstring starts
                            in_docstring = True
                            docstring_char = quote
                            result.append('\n')
                            i += 1
                            continue
            
            # Not in docstring - check for inline comments
            if '#' in stripped:
                # Make sure # is not inside a string
                in_string = False
                string_char = None
                for j, char in enumerate(stripped):
                    if char in ('"', "'"):
                        if not in_string:
                            in_string = True
                            string_char = char
                        elif string_char == char:
                            in_string = False
                    if char == '#' and not in_string:
                        # Found a real comment
                        result.append(stripped[:j] + '\n')
                        i += 1
                        break
                else:
                    # No unquoted # found
                    result.append(line)
                    i += 1
            else:
                result.append(line)
                i += 1
        else:
            # Inside a multi-line docstring
            if docstring_char in line:
                # Check if it closes here
                in_docstring = False
                result.append('\n')
            # else skip the line
            i += 1
    
    return ''.join(result)


def strip_sh_comments(content: str) -> str:
    """Remove # comments from shell scripts, preserving lines inside quoted strings."""
    lines = content.splitlines(keepends=True)
    result = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith('#'):
            result.append('\n')
            continue
        
        # Check for inline # that's not inside quotes
        in_sq = False
        in_dq = False
        for i, ch in enumerate(stripped):
            if ch == "'" and not in_dq:
                in_sq = not in_sq
            elif ch == '"' and not in_sq:
                in_dq = not in_dq
            elif ch == '#' and not in_sq and not in_dq:
                result.append(stripped[:i] + '\n')
                break
        else:
            result.append(line)
    return ''.join(result)


def strip_yaml_comments(content: str) -> str:
    """Remove # comments from YAML/Dockerfile."""
    lines = content.splitlines(keepends=True)
    result = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith('#'):
            result.append('\n')
            continue
        if '#' in stripped:
            in_dq = False
            in_sq = False
            for i, ch in enumerate(stripped):
                if ch == "'" and not in_dq:
                    in_sq = not in_sq
                elif ch == '"' and not in_sq:
                    in_dq = not in_dq
                elif ch == '#' and not in_sq and not in_dq:
                    result.append(stripped[:i] + '\n')
                    break
            else:
                result.append(line)
        else:
            result.append(line)
    return ''.join(result)


for fpath in FILES:
    if not fpath.exists():
        print(f"SKIP (not found): {fpath}")
        continue
    
    content = fpath.read_text(encoding='utf-8')
    original = content
    
    suffix = fpath.suffix.lower()
    name = fpath.name.lower()
    
    if suffix == '.py' or name == 'manage.py':
        new_content = strip_python_comments(content)
    elif suffix in ('.sh',) or fpath.name == 'Dockerfile':
        new_content = strip_sh_comments(content)
    elif suffix in ('.yml', '.yaml'):
        new_content = strip_yaml_comments(content)
    else:
        print(f"SKIP (unknown type): {fpath}")
        continue
    
    if new_content != original:
        fpath.write_text(new_content, encoding='utf-8')
        print(f"CLEANED: {fpath}")
    else:
        print(f"NO CHANGE: {fpath}")

print("\nDone.")
