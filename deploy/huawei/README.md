# GenRutas en Huawei Cloud

Guía para subir GenRutas a un servidor de Huawei Cloud (ECS) con Docker. La app queda en
`http://<IP pública>/` y el pronóstico de demanda corre con **MindSpore**, el framework de IA de
Huawei, combinado con gradient boosting.

## Qué usa de Huawei

| Pieza | Servicio o tecnología | Para qué |
|---|---|---|
| Pronóstico de demanda | **MindSpore** (red neuronal, CPU) | Pronostica los pasajeros del día |
| Servidor | **Elastic Cloud Server (ECS)** | Corre la API (FastAPI) y la app web |
| Datos y modelos (opcional) | **Object Storage Service (OBS)** | Guarda los CSV y el checkpoint del modelo |
| Entrenamiento (opcional) | **ModelArts** | Reentrena el modelo con `entrenar_mindspore.py` |

## 1. Crear el servidor (lo haces tú en la consola)

1. Entra a la consola de Huawei Cloud y elige la región de Latinoamérica (de preferencia
   **LA-Mexico City2**).
2. **Elastic Cloud Server → Buy ECS**, usando el paquete de prueba gratis (Free Packages) si lo
   tienes: 1 vCPU, 2 GiB.
3. Imagen: **Ubuntu 22.04** (pública).
4. Red: deja la VPC por defecto y pide una **IP elástica (EIP)** para que tenga IP pública.
5. Grupo de seguridad: agrega una regla de **entrada TCP 80 desde 0.0.0.0/0** (para ver la app).
6. Acceso: elige **contraseña** y escríbela tú; no la compartas en el chat.

## 2. Entrar al servidor

En la lista de ECS, botón **Remote Login** (se abre una terminal en el navegador) o por SSH:

```bash
ssh root@<IP pública>
```

## 3. Instalar Docker y bajar GenRutas

```bash
# Memoria extra (swap) para que la compilación quepa en 2 GiB
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile

# Docker con el plugin de compose
curl -fsSL https://get.docker.com | sh

# Código (rama dev del repositorio público)
git clone -b dev https://github.com/mi-brito/Genrutas.git
cd Genrutas
```

## 4. Levantar la app

```bash
docker compose -f docker-compose.huawei.yml up -d --build
```

La primera vez tarda unos 10 minutos (instala MindSpore y compila la app). Para ver el avance:

```bash
docker compose -f docker-compose.huawei.yml logs -f backend
```

Cuando el backend diga `Application startup complete`, abre `http://<IP pública>/`.

Comprobación rápida desde el servidor:

```bash
curl http://localhost/api/health
curl -s http://localhost/api/cu/escenario | python3 -c "import sys,json; m=json.load(sys.stdin)['modelo']; print(m['motor'], m['modelo'])"
```

### Elegir el motor del pronóstico

| `GENRUTAS_MOTOR` | Modelo | Error en el año de prueba (ago 2025 – jul 2026) |
|---|---|---|
| `sklearn` | Gradient boosting | 11.4% |
| `ensamble` (por defecto en Huawei Cloud) | Promedio de gradient boosting y MindSpore | 13.1% |
| `mindspore` | Red neuronal de MindSpore | 16.2% |

Referencias simples: 21.1% (mismo día de la semana anterior) y 25.2% (promedio por día de la semana).

```bash
GENRUTAS_MOTOR=mindspore docker compose -f docker-compose.huawei.yml up -d
```

## 5. Entrenar y guardar el modelo de MindSpore (opcional)

En el servidor o en tu computadora (Python 3.9 a 3.11):

```bash
cd backend
pip install -r requirements-huawei.txt
python entrenar_mindspore.py --datos datos/cu --salida salida_modelo
```

Deja `salida_modelo/demanda_mindspore.ckpt` y `salida_modelo/metricas.json`. Para guardarlos en
OBS, crea un bucket en la consola y súbelos desde la consola o con `obsutil`.

En **ModelArts** el mismo script sirve como trabajo de entrenamiento: código en `backend/`,
archivo de arranque `entrenar_mindspore.py`, carpeta de datos (`--datos`) y de salida
(`--salida`) conectadas a carpetas de OBS.

## 6. Apagar para no pagar

Cuando termine la prueba gratis, Huawei Cloud cobra la tarifa normal. Al terminar la demo:

- **ECS → More → Stop**, y si ya no lo usas, **Delete** (con la EIP y el disco).
- Revisa **Billing Center** para confirmar que no quedan recursos cobrando.

## Notas de seguridad

- La app compilada no lleva la clave de Gemini (`GEMINI_API_KEY` va vacía en el Dockerfile del
  frontend); el asistente de IA del modo libre queda desactivado en la nube.
- No subas `frontend/.env.local` ni contraseñas al repositorio.
