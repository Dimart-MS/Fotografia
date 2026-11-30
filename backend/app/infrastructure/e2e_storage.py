"""Almacenamiento efimero en memoria, sin llamadas a Supabase Storage."""
from uuid import uuid4
from fastapi import HTTPException
from app.core.config import settings

class E2EStorage:
    def __init__(self):
        if not settings.E2E_TRANSACTION_ENABLED:
            raise RuntimeError("Storage E2E fuera de modo transaccional")
        self.objetos = {}
        self.enlaces = {}

    def enlace(self, ruta, metodo, mime=None):
        token = uuid4().hex
        self.enlaces[token] = (ruta, metodo, mime)
        return "/api/e2e-archivos/" + token

    def crear_url_subida(self, ruta, content_type):
        return {"signed_url": self.enlace(ruta, "PUT", content_type), "ruta": ruta, "token": None}

    def subir(self, ruta, contenido, tipo_mime):
        if ruta in self.objetos or not 0 < len(contenido) <= 50 * 1024 * 1024:
            raise HTTPException(400, "Objeto E2E invalido")
        self.objetos[ruta] = (bytes(contenido), tipo_mime)

    def verificar(self, ruta, mime, tamano):
        objeto = self.objetos.get(ruta)
        if objeto is None or objeto[1] != mime or len(objeto[0]) != tamano:
            raise HTTPException(400, "Archivo E2E no subido o inconsistente")

    def eliminar_objeto_fallido(self, ruta):
        self.objetos.pop(ruta, None)
        return True

    def crear_url_descarga(self, ruta, segundos=3600):
        if ruta not in self.objetos:
            raise HTTPException(404, "Objeto E2E inexistente")
        return self.enlace(ruta, "GET")

    url_firmada = crear_url_descarga

    def resolver(self, token, metodo):
        enlace = self.enlaces.get(token)
        if enlace is None or enlace[1] != metodo:
            raise HTTPException(404, "Enlace E2E invalido")
        return enlace
