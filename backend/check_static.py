import os, re
static_dir = os.path.join('app', 'static')
templates_dir = os.path.join('app', 'templates')

referenced_static = set()
for root, dirs, files in os.walk(templates_dir):
    for f in files:
        if f.endswith('.html'):
            try:
                with open(os.path.join(root, f), 'r', encoding='utf-8') as file:
                    content = file.read()
                    matches = re.findall(r"url_for\(\s*'static'\s*,\s*filename\s*=\s*['\"](.+?)['\"]\s*\)", content)
                    for m in matches:
                        referenced_static.add(m)
            except Exception as e:
                print(f"Error reading {f}: {e}")

missing_static = []
for s in referenced_static:
    full_path = os.path.join(static_dir, s.replace('/', os.sep))
    if not os.path.exists(full_path):
        missing_static.append(s)

if missing_static:
    print('MISSING STATIC FILES:')
    for m in missing_static:
        print(f' - {m}')
else:
    print('ALL REFERENCED STATIC FILES EXIST')
