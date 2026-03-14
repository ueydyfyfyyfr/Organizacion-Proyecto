# Simulador de jerarquía de memoria

Ejemplo funcional para Organización del Computador. Incluye:
- Jerarquía: registros, cache, RAM y almacenamiento
- Accesos: secuencial, aleatorio, repetido y matriz grande
- Políticas de cache: LRU, FIFO, Random
- Métricas: latencia, throughput y accesos por nivel
- UI web con simulación paso a paso y comparador

## Cómo ejecutar

1. Abre una terminal en `memsim`.
2. Ejecuta:

```bash
python server.py
```

3. Abre `http://127.0.0.1:8000` en el navegador.

## Endpoints principales

- `GET /api/status`
- `POST /api/config`
- `POST /api/dataset`
- `POST /api/policy`
- `GET /api/step`
- `GET /api/run?steps=100`
- `GET /api/compare?policies=lru,fifo,random`

## Estructura

- `core/` motor de simulación
- `static/` UI web
- `server.py` servidor HTTP

## Notas

Este ejemplo es base. Para cumplir el mínimo de 900–1200 líneas, separa más módulos,
agrega visualizaciones, más casos de prueba y documentación.
