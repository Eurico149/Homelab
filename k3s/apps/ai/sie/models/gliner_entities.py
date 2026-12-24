import ctypes

from sie_server.adapters.gliner2.entities import GLiNER2EntitiesAdapter


class GLiNEREntitiesAdapter(GLiNER2EntitiesAdapter):
    def unload(self) -> None:
        super().unload()
        ctypes.CDLL("libc.so.6").malloc_trim(0)
