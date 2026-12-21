<div align="center">

# 🅿️ ParkSmart Málaga

### Asistente inteligente para buscar aparcamiento en Málaga con datos abiertos

Escribe a dónde vas y ParkSmart te dice **dónde dejar el coche**: parkings municipales con plazas libres
**en directo**, calles con aparcamiento gratuito o zona azul y sitios donde **no** se puede aparcar
(vados, carga y descarga, líneas amarillas).

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Pygame](https://img.shields.io/badge/Pygame-interfaz-2ea44f)
![Pandas](https://img.shields.io/badge/Pandas-datos-150458?logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-cálculos-013243?logo=numpy&logoColor=white)
![Requests](https://img.shields.io/badge/Requests-HTTP-555)
![OpenCV](https://img.shields.io/badge/OpenCV-visión-5C3EE8?logo=opencv&logoColor=white)
![Tests](https://img.shields.io/badge/tests-34%20pasan-brightgreen)
![Licencia](https://img.shields.io/badge/licencia-MIT-blue)

<img src="docs/img/mapa.png" alt="Pantalla del mapa de ParkSmart Málaga" width="820">

</div>

---

## 📑 Índice

1. [Qué es y para qué sirve](#-qué-es-y-para-qué-sirve)
2. [Objetivos](#-objetivos)
3. [Datos abiertos utilizados](#-datos-abiertos-utilizados)
4. [Funcionalidades](#-funcionalidades)
5. [Uso de las librerías](#-uso-de-las-librerías)
6. [Pantallas](#-pantallas)
7. [Arquitectura](#-arquitectura)
8. [Instalación y uso](#-instalación-y-uso)
9. [Pruebas](#-pruebas)
10. [Planificación del desarrollo](#-planificación-del-desarrollo)
11. [Limitaciones y aviso](#-limitaciones-y-aviso)
12. [Próximas mejoras](#-próximas-mejoras)

---

## 💡 Qué es y para qué sirve

**ParkSmart Málaga** es una aplicación de escritorio hecha en Python que convierte los datos abiertos
del Ayuntamiento de Málaga en un mapa interactivo para encontrar aparcamiento.

### El problema

Aparcar en el centro de Málaga es lento y caro: se dan vueltas sin saber qué parking tiene sitio, en qué
calles es zona azul y dónde está prohibido. El Ayuntamiento publica muchos de estos datos, pero repartidos
en varios CSV con coordenadas, identificadores y textos en HTML que un ciudadano no puede usar tal cual.

### La solución

ParkSmart descarga esos datos, los **cruza y limpia**, los combina con el mapa de calles de
OpenStreetMap y los presenta en una interfaz sencilla:

- 🔎 Buscas una calle o un barrio.
- 🗺️ Ves en el mapa, por colores, dónde se puede aparcar y dónde no.
- 🏆 Recibes las **5 mejores opciones** ordenadas por distancia, precio y ocupación.
- 📊 Consultas qué parkings están llenos ahora y a qué horas suele haber más sitio.

### ¿Quién la usaría y cuándo?

| Usuario | Situación |
|---|---|
| Conductor que va al centro | Antes de salir, para elegir parking y no dar vueltas |
| Personas con movilidad reducida | Localizar plazas PMR y parkings accesibles |
| Visitantes y turistas | No conocen las zonas SARE ni los parkings |
| Repartidores | Ver zonas de carga y descarga y sus horarios |

### ¿Qué aporta frente a mirar los datos originales?

Los CSV del portal no dicen *"aparca aquí"*: el de ocupación solo trae un `id` y un número de plazas libres,
el nombre está en otro fichero y la ubicación en un tercero con coordenadas en formato WKT. ParkSmart los
**une**, calcula la **ocupación**, la **distancia** a tu destino y una **puntuación**, y lo muestra en un mapa.

---

## 🎯 Objetivos

**Objetivo general:** ayudar a los ciudadanos de Málaga a encontrar aparcamiento más rápido usando datos
públicos reales, para ahorrar tiempo, reducir el tráfico de búsqueda y evitar multas.

**Objetivos específicos:**

1. Descargar automáticamente los conjuntos de datos de aparcamiento del portal municipal.
2. Unir la ocupación en directo con el nombre y la ubicación de cada parking.
3. Clasificar las calles en 7 tipos de zona a partir de OpenStreetMap.
4. Recomendar las mejores opciones según distancia, precio y plazas libres.
5. Mostrar estadísticas de ocupación (media, percentiles, hora punta).
6. Ofrecer una interfaz gráfica clara e interactiva con Pygame.

---

## 📂 Datos abiertos utilizados

Todos los conjuntos son del [portal de datos abiertos del Ayuntamiento de Málaga](https://datosabiertos.malaga.eu/),
con licencia **CC BY 4.0**. Las rutas están en [`parksmart/config.py`](parksmart/config.py) y se pueden
cambiar con variables de entorno si el portal las modifica.

### 1. Ocupación de aparcamientos públicos municipales

| | |
|---|---|
| **URL** | `https://datosabiertos.malaga.eu/recursos/aparcamientos/ocupappublicosmun/ocupappublicosmun.csv` |
| **Formato** | CSV |
| **Contenido** | Plazas libres de cada parking municipal en este momento |
| **Campos** | `id`, `libres`, `dato` |
| **Actualización** | Continua (cada pocos minutos) |
| **Uso en la app** | Plazas libres en directo, ocupación, histórico propio |

### 2. Catálogo de aparcamientos

| | |
|---|---|
| **URL** | `https://datosabiertos.malaga.eu/recursos/aparcamientos/ocupappublicosmun/catalogo.csv` |
| **Formato** | CSV |
| **Contenido** | Correspondencia entre el `id` de la ocupación y el nombre del parking |
| **Uso en la app** | Poner nombre a cada dato de ocupación |

### 3. Ubicación de aparcamientos públicos municipales

| | |
|---|---|
| **URL** | `https://datosabiertos.malaga.eu/recursos/aparcamientos/ubappublicosmun/da_aparcamientosPublicosMunicipales-4326.csv` |
| **Formato** | CSV (coordenadas EPSG:4326) |
| **Campos** | `NOMBRE`, `DIRECCION`, geometría (`POINT (lon lat)`), `NROPLAZAS`, `PRECIOS`, `HORARIOS`, `ACCESOPMR` |
| **Uso en la app** | Situar cada parking en el mapa, plazas totales, precio, horario, accesibilidad |

### 4. Aparcamientos para personas con movilidad reducida

| | |
|---|---|
| **URL** | `https://datosabiertos.malaga.eu/recursos/transporte/trafico/da_aparcamientosMovilidadReducida-4326.csv` |
| **Formato** | CSV (coordenadas EPSG:4326) |
| **Campos** | `wkb_geometry` (ubicación), `description` (HTML con la información de la plaza) |
| **Uso en la app** | Mostrar las plazas PMR en el mapa |

### Datos complementarios

| Fuente | Para qué |
|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/) vía [Overpass API](https://overpass-api.de/) | Calles, aparcamiento en la calle, zona azul, vados, carga y descarga |
| [Nominatim](https://nominatim.org/) | Convertir el texto que escribe el usuario en coordenadas |

### Operaciones sobre los datos

- **Limpieza:** quitar HTML de las descripciones, normalizar nombres (tildes, mayúsculas), descartar
  filas sin coordenadas o fuera de Málaga.
- **Extracción:** leer las coordenadas de textos WKT `POINT (-4.42 36.72)` con expresiones regulares;
  sacar un precio por hora de textos libres como `0,045 €/min`.
- **Unión:** ocupación ↔ catálogo por `id`, y catálogo ↔ ubicación por **parecido de nombres**
  (índice de Jaccard), porque los dos ficheros no escriben igual el nombre.
- **Cálculo:** ocupación = 1 − libres / plazas, distancias, puntuación y estadísticas.
- **Histórico:** cada consulta guarda una foto de la ocupación para calcular el perfil por horas.

---

## ✨ Funcionalidades

| # | Funcionalidad | Dónde |
|---|---|---|
| 1 | **Buscador de destino**: escribe una calle o barrio y el mapa se centra allí | Mapa |
| 2 | **Mapa interactivo por colores**: arrastrar, zoom con la rueda y clic para ver detalles | Mapa |
| 3 | **Filtros de la leyenda**: oculta o muestra cada tipo de zona con un clic | Mapa |
| 4 | **Recomendador**: las 5 mejores opciones por distancia, precio y ocupación | Mapa |
| 5 | **Parkings en directo**: tabla con plazas libres y barra de ocupación, ordenable y filtrable | Parkings |
| 6 | **Estadísticas**: media, mediana, percentil 90, desviación y gráfico por parking | Estadísticas |
| 7 | **Perfil por horas**: a qué hora suele estar todo lleno y cuál es la mejor hora | Estadísticas |
| 8 | **Análisis de fotos (experimental)**: detecta bordillos amarillos, señales de prohibido y placas de vado | Terminal |
| 9 | **Modo sin conexión** con datos de ejemplo para probar sin Internet | Toda la app |

### Leyenda del mapa

| Color | Significado |
|---|---|
| 🟢 Verde | Aparcamiento gratuito |
| 🔵 Azul | Zona azul / SARE |
| 🟣 Morado | Parking de pago (borde verde, naranja o rojo según lo lleno que esté) |
| 🔴 Rojo | Prohibido aparcar (vados, carga y descarga, líneas amarillas) |
| 🟠 Naranja | Restricción horaria |
| ⚪ Gris | Zona sin verificar |
| 🩵 Cian | Plaza para personas con movilidad reducida |

---

## 🧰 Uso de las librerías

Las cuatro librerías obligatorias se usan en partes reales del programa, no solo se importan.

### Requests: obtención de datos

[`malaga_open_data.py`](parksmart/malaga_open_data.py) · [`data_sources.py`](parksmart/data_sources.py) · [`geocode.py`](parksmart/geocode.py)

- `requests.get` descarga los 4 CSV del portal municipal con `timeout` y control de errores
  (`raise_for_status`).
- `requests.post` envía la consulta a Overpass para obtener calles y aparcamientos de OpenStreetMap.
- `requests.get` a Nominatim con parámetros (`viewbox`, `bounded`) para buscar direcciones solo dentro de Málaga.
- Caché en disco: la ocupación caduca a los 15 minutos y el resto a las 24 horas, para no saturar los servidores.

### Pandas: lectura, filtrado y transformación

[`malaga_open_data.py`](parksmart/malaga_open_data.py) · [`classifier.py`](parksmart/classifier.py)

- `read_csv` con detección automática del separador y de la codificación.
- `str.extract` con expresión regular para sacar latitud y longitud de la geometría WKT.
- `merge` para unir ocupación y catálogo por `id`.
- `map` / `apply` para limpiar HTML, normalizar nombres y convertir tarifas en €/h.
- `dropna`, `drop_duplicates`, `between` para filtrar datos incompletos o fuera de Málaga.
- `groupby("hora").mean()` sobre el histórico para el perfil de ocupación por horas.
- `sort_values` y filtros booleanos en la tabla de parkings (más libres, más cerca, más barato, con PMR).
- Clasificación de los elementos de OpenStreetMap en un `DataFrame` con su categoría y motivo.

### NumPy: cálculos y estadística

[`scoring.py`](parksmart/scoring.py) · [`malaga_open_data.py`](parksmart/malaga_open_data.py)

- **Fórmula de Haversine vectorizada**: distancia en metros desde el destino a todos los puntos a la vez.
- **Puntuación** de cada opción: normaliza distancia, precio y ocupación al rango 0–1 y aplica pesos
  (60 % distancia, 25 % precio, 15 % ocupación). Los parkings llenos y los sitios a más de 1,5 km se descartan.
- `argsort` para ordenar las recomendaciones.
- Estadísticas: `mean`, `median`, `percentile(90)`, `std`, recuento de parkings casi llenos (`occ >= 0.9`).
- Perfil horario en un array de 24 posiciones; `nanargmax` / `nanargmin` para la hora punta y la mejor hora.
- `clip` y `errstate` para calcular la ocupación sin errores cuando faltan datos.

### Pygame: interfaz gráfica e interacción

[`ui/app.py`](parksmart/ui/app.py)

- 4 pantallas con barra de navegación: Inicio, Mapa, Parkings y Estadísticas.
- Mapa dibujado a mano: proyección de coordenadas a píxeles, calles con `draw.lines`, parkings con `draw.circle`.
- Eventos de ratón y teclado: escribir en el buscador, arrastrar el mapa, zoom con la rueda, clic en
  elementos, botones y filas de la tabla.
- Gráficos propios: barras de ocupación, KPI y gráfico por horas.
- La descarga de datos va en un hilo aparte para que la ventana no se congele.

### Librería adicional: OpenCV (justificada)

[`vision.py`](parksmart/vision.py)

Responde a la parte de *reconocimiento de imágenes* de la idea original. Con filtros de color HSV,
contornos y la transformada de Hough detecta en una foto de la calle:

- bordillos pintados de amarillo,
- señales circulares azules con borde rojo (prohibido estacionar),
- placas de vado (rectángulo blanco con zona roja).

Es una heurística experimental, no un modelo entrenado: sirve para avisar de una posible prohibición,
nunca para asegurar que se puede aparcar.

---

## 🖥️ Pantallas

> Las capturas se han generado con los **datos de ejemplo** del repositorio (modo sin conexión).
> Con conexión, la app muestra los parkings reales del Ayuntamiento.

### 1. Pantalla principal

<img src="docs/img/inicio.png" width="760">

Resumen en directo de la ciudad (plazas libres totales, ocupación media, parkings casi llenos) y un menú
con tres tarjetas para ir a cada sección. La barra superior permite cambiar de pantalla en cualquier momento.

### 2. Pantalla de visualización: el mapa

<img src="docs/img/mapa.png" width="760">

Mapa de la zona con cada tramo de calle coloreado según si se puede aparcar. El usuario puede
**arrastrar**, hacer **zoom** con la rueda y **hacer clic** en cualquier elemento para ver su información
en el panel inferior derecho.

### 3. Pantalla de interacción: buscar y filtrar

<img src="docs/img/mapa_filtrado.png" width="760">

El usuario escribe su destino en el buscador y pulsa **Enter** o **Buscar**. Haciendo clic en la leyenda
oculta categorías: aquí solo se ven los sitios donde **sí** se puede aparcar.

### 4. Pantalla de resultados: parkings y estadísticas

<img src="docs/img/parkings.png" width="760">

Tabla de parkings municipales con plazas libres, barra de ocupación (verde, naranja o rojo), distancia,
precio y horario. Se puede ordenar y filtrar, y al hacer clic en una fila el mapa va a ese parking.

<img src="docs/img/estadisticas.png" width="760">

Indicadores calculados con NumPy, ocupación de cada parking y ocupación media por hora del día.

---

## 🏗️ Arquitectura

```mermaid
flowchart LR
    subgraph Fuentes
        A[Portal datos abiertos<br/>Ayuntamiento de Málaga]
        B[OpenStreetMap<br/>Overpass]
        C[Nominatim]
        D[Foto de la calle]
    end
    subgraph Datos["Requests + Pandas"]
        E[malaga_open_data.py<br/>descarga, limpieza y unión]
        F[data_sources.py<br/>OSM + caché + modo sin conexión]
        G[classifier.py<br/>etiquetas OSM → 7 categorías]
        H[geocode.py<br/>texto → coordenadas]
    end
    subgraph Calculo["NumPy"]
        I[scoring.py<br/>distancias y puntuación]
        J[estadísticas<br/>media, p90, perfil horario]
    end
    K[vision.py<br/>OpenCV]
    L[ui/app.py<br/>Pygame: 4 pantallas]

    A --> E
    B --> F --> G
    C --> H
    D --> K
    E --> I & J
    G --> I
    H --> L
    I & J --> L
```

### Estructura del proyecto

```
parksmart-malaga/
├── parksmart/
│   ├── __main__.py          # punto de entrada y opciones de terminal
│   ├── config.py            # URLs, caché y pesos de la puntuación
│   ├── models.py            # Category (7 tipos de zona) y Feature
│   ├── malaga_open_data.py  # datos abiertos de Málaga: descarga, unión y estadísticas
│   ├── data_sources.py      # OpenStreetMap, combinación de fuentes y modo sin conexión
│   ├── classifier.py        # clasificación de etiquetas de OpenStreetMap
│   ├── scoring.py           # Haversine y recomendaciones con NumPy
│   ├── geocode.py           # búsqueda de direcciones
│   ├── vision.py            # análisis de fotos con OpenCV (experimental)
│   └── ui/app.py            # interfaz Pygame
├── data/sample_malaga.json  # barrio INVENTADO para el modo sin conexión
├── scripts/                 # generar datos de ejemplo y capturas
├── tests/                   # 34 pruebas con pytest
├── docs/img/                # capturas de las pantallas
└── .github/workflows/       # pruebas automáticas en cada push
```

---

## 🚀 Instalación y uso

Necesitas **Python 3.10 o superior**.

```bash
git clone https://github.com/alestagli919/parksmart-malaga.git
cd parksmart-malaga

python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### Abrir la aplicación

```bash
python -m parksmart                     # con datos reales (necesita Internet)
python -m parksmart --offline           # con los datos de ejemplo
python -m parksmart --buscar "Teatinos" # empieza buscando un destino
```

**Controles:** escribe en el buscador y pulsa `Enter` · arrastra para mover el mapa · rueda para el zoom ·
clic en la leyenda para filtrar · `Esc` vuelve al inicio o cierra.

### Sin ventana (terminal)

```bash
python -m parksmart --buscar "calle Larios" --sin-ventana
```

Ejemplo de salida con `--offline` (datos de ejemplo):

```
Destino: Calle Larios (36.71960, -4.42220) · datos: datos de ejemplo

1. Aparcamiento gratuito                 49 m    1 min  gratis
2. Aparcamiento gratuito                120 m    2 min  gratis
3. Zona azul / SARE                      72 m    1 min  ~1.00 €/h
...
```

### Analizar una foto (experimental)

```bash
python -m parksmart --foto mi_calle.jpg
```

### Configuración opcional

| Variable de entorno | Para qué |
|---|---|
| `PARKSMART_OCUPACION_URL`, `PARKSMART_CATALOGO_URL`, `PARKSMART_UBICACION_URL`, `PARKSMART_PMR_URL` | Cambiar la ruta de un CSV si el portal la modifica |
| `PARKSMART_OVERPASS_URL` | Usar otro servidor de Overpass |
| `PARKSMART_CACHE` | Carpeta de la caché y del histórico (por defecto `~/.cache/parksmart`) |

---

## 🧪 Pruebas

```bash
pip install -r requirements-dev.txt
pytest -q
```

34 pruebas que no necesitan Internet: procesado de los CSV del portal (columnas reales, WKT, precios,
unión por nombre), clasificación de etiquetas de OpenStreetMap, distancias y recomendaciones, estadísticas
y detección de imágenes. Se ejecutan solas en GitHub Actions en cada `push`.

---

## 🗓️ Planificación del desarrollo

| Fase | Tarea | Resultado |
|---|---|---|
| 1 | Obtención y estudio de los datos | Revisar los conjuntos del portal y sus columnas |
| 2 | Procesamiento y análisis | `malaga_open_data.py`, `classifier.py` |
| 3 | Funcionalidades | Recomendador y estadísticas (`scoring.py`) |
| 4 | Interfaz gráfica | Las 4 pantallas en Pygame |
| 5 | Integración | Unir fuentes, caché, modo sin conexión |
| 6 | Pruebas y corrección | `pytest` + GitHub Actions |
| 7 | Documentación y publicación | Este README y el repositorio |

---

## ⚠️ Limitaciones y aviso

- **La app orienta, no garantiza.** Indica dónde *suele* poderse aparcar, pero no sabe si una plaza concreta
  está libre ni sustituye a la señalización real. Respeta siempre las señales de la calle.
- **Aparcamiento en la calle:** sale de OpenStreetMap, que en Málaga no está completo. Por eso existe la
  categoría *Zona sin verificar*.
- **Vados:** no hay un conjunto de datos público de vados de Málaga; los que aparecen son los mapeados
  en OpenStreetMap.
- **Zona azul (SARE):** se muestra donde OpenStreetMap la tiene marcada; el Ayuntamiento no publica todavía
  el detalle de calles SARE como dato abierto.
- **Google Street View** no permite el análisis automático de sus imágenes, así que el módulo de visión
  solo debe usarse con fotos propias o con licencia abierta.
- **Datos de ejemplo:** `data/sample_malaga.json` es un barrio inventado, solo para probar sin conexión.

---

## 🔭 Próximas mejoras

- [ ] Ruta a pie desde el parking hasta el destino.
- [ ] Predicción de ocupación por hora con el histórico acumulado.
- [ ] Mapa de fondo con teselas de OpenStreetMap.
- [ ] Modelo de visión entrenado para señales de tráfico españolas.
- [ ] Versión web o móvil.

---

<div align="center">

Hecho por **Alejandro Liñán** · 2.º ASIR · CPIFP Alan Turing (Málaga)

Datos: © Ayuntamiento de Málaga (CC BY 4.0) · © colaboradores de OpenStreetMap (ODbL)

</div>
