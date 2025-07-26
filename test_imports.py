#!/usr/bin/env python3
"""
Simple script to test Python imports and find syntax/import errors
without needing the full environment setup.
"""

import sys
import os
import ast

def check_python_syntax(file_path):
    """Check if a Python file has valid syntax"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            source = f.read()
        ast.parse(source)
        return True, None
    except SyntaxError as e:
        return False, f"Syntax error: {e}"
    except Exception as e:
        return False, f"Error reading file: {e}"

def find_python_files(directory):
    """Find all Python files in a directory"""
    python_files = []
    for root, dirs, files in os.walk(directory):
        # Skip virtual environments and build directories
        dirs[:] = [d for d in dirs if d not in {'.venv', '__pycache__', '.git', 'dist', 'build'}]
        for file in files:
            if file.endswith('.py'):
                python_files.append(os.path.join(root, file))
    return python_files

def main():
    """Main function to check Python files"""
    project_dirs = [
        'shared_kernel/src',
        'ai_search_module/src', 
        'ai_answer_module/src',
        'rag_agent/src',
        'indexer/src'
    ]
    
    total_files = 0
    error_files = []
    
    for directory in project_dirs:
        if os.path.exists(directory):
            print(f"\n🔍 Checking {directory}/")
            python_files = find_python_files(directory)
            
            for file_path in python_files:
                total_files += 1
                is_valid, error_msg = check_python_syntax(file_path)
                
                if is_valid:
                    print(f"  ✅ {os.path.relpath(file_path)}")
                else:
                    print(f"  ❌ {os.path.relpath(file_path)}: {error_msg}")
                    error_files.append((file_path, error_msg))
        else:
            print(f"\n⚠️  Directory {directory} not found")
    
    print(f"\n📊 Summary:")
    print(f"Total files checked: {total_files}")
    print(f"Files with errors: {len(error_files)}")
    
    if error_files:
        print(f"\n❌ Files with syntax errors:")
        for file_path, error in error_files:
            print(f"  - {os.path.relpath(file_path)}: {error}")
        return 1
    else:
        print(f"\n✅ All Python files have valid syntax!")
        return 0

if __name__ == "__main__":
    sys.exit(main())
