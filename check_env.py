import sys
import importlib.util
from pathlib import Path

print('Python executable:', sys.executable)
print('Python version:', sys.version)
print('Module spec for langchain_openai:', importlib.util.find_spec('langchain_openai'))
print('Module spec for langchain:', importlib.util.find_spec('langchain'))
print('Working directory:', Path.cwd())
