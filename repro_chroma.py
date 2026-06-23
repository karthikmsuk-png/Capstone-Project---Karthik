import traceback
from app.services.vector_store import VectorStoreService

try:
    VectorStoreService()
    print('VECTOR_STORE_OK')
except Exception as exc:
    print(type(exc).__name__)
    print(exc)
    traceback.print_exc()
