import importlib

mods = [
    'langchain_openai',
    'langchain_core',
    'langgraph',
    'fastapi',
    'gradio'
]

for name in mods:
    try:
        importlib.import_module(name)
        print(f'OK: {name}')
    except Exception as e:
        print(f'FAIL: {name}: {e}')

try:
    from app.api.app import create_app
    print('OK: app.api.app')
except Exception as e:
    print(f'FAIL: app.api.app: {e}')
