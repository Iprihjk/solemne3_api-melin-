API REST - Estaciones de calidad del aire

Autores: Priscila Melin y Darlyn Ulloa
Asignatura: Taller de Programación II
Evaluación: Solemne 3

Descripción

API REST desarrollada en Python para administrar estaciones de calidad del aire. Permite registrar, consultar, modificar y eliminar estaciones, utilizando Cloudflare Workers y una base de datos D1.

Enlaces del proyecto

- Repositorio GitHub: https://github.com/priscilamelin05/solemne3_api-melin-
- API: https://solemne3-api-melin.priscilamelin05.workers.dev
- Formulario web: https://priscilamelin05.github.io/solemne3_api-melin-/

Recurso: estaciones

Cada estación contiene los siguientes campos:

- "id": identificador único.
- "nombre": nombre de la estación.
- "comuna": comuna donde se encuentra.
- "tipo": Urbana o Rural.
- "pm25": nivel de material particulado PM2.5, entre 0 y 1000.

Endpoints

Método| Ruta| Función
GET| "/estaciones"| Lista las estaciones.
GET| "/estaciones/{id}"| Consulta una estación.
POST| "/estaciones"| Crea una estación.
PUT| "/estaciones/{id}"| Reemplaza una estación.
PATCH| "/estaciones/{id}"| Modifica parcialmente una estación.
DELETE| "/estaciones/{id}"| Elimina una estación.

Ejemplos de uso

GET - Consultar estaciones

GET /estaciones

POST - Crear una estación

{
  "nombre": "Estacion Prueba",
  "comuna": "Santiago",
  "tipo": "Urbana",
  "pm25": 85
}

PUT - Reemplazar una estación

{
  "nombre": "Estacion Actualizada",
  "comuna": "Temuco",
  "tipo": "Urbana",
  "pm25": 110
}

PATCH - Modificar parcialmente

{
  "pm25": 120
}

DELETE - Eliminar una estación

DELETE /estaciones/1

Validaciones y seguridad

- Límite de 25 solicitudes cada 10 segundos por IP.
- Máximo de 100 estaciones registradas.
- Los campos de texto permiten hasta 60 caracteres.
- El valor de PM2.5 debe estar entre 0 y 1000.
- Se valida que el tipo sea Urbana o Rural.
- El cuerpo JSON tiene un límite de 2 KB.
- Se utilizan consultas SQL parametrizadas para proteger la base de datos.
- Los errores internos no exponen información sensible.

Estructura del repositorio

solemne3_api-melin-/
├── src/
│   └── entry.py
├── docs/
│   ├── index.html
│   └── .gitkeep
├── wrangler.toml
└── README.md

Tecnologías utilizadas

- Python
- Cloudflare Workers
- Cloudflare D1
- GitHub
- GitHub Pages
- HTML, CSS y JavaScript

Despliegue

La API se encuentra desplegada en Cloudflare Workers y el formulario web está publicado mediante GitHub Pages.
