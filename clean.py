import os

def clean_file(path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    original = content
    content = content.replace('—', '--')
    content = content.replace('──', '--')
    content = content.replace('•', '-')

    if content != original:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Cleaned {path}")

for root, _, files in os.walk('.'):
    if '__pycache__' in root or '.pytest_cache' in root:
        continue
    for file in files:
        if file.endswith('.py') or file.endswith('.txt') or file.endswith('.json'):
            clean_file(os.path.join(root, file))
