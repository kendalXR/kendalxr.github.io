# Daniel Lozano · KendalXR

Mi página de links y proyectos: **https://kendal-dev.github.io**

Aprendiendo IA en AWS · XR en Meta Quest 3 · Santa Cruz, Bolivia.

## Qué tiene

- Un planeta en pixel art que se terraforma solo (de Marte a habitable), dibujado en un `canvas` de 100×80 px y escalado sin suavizar. Tiene botón para pausarlo.
- Un cielo de estrellas en pixel que titilan.
- Los links y cuatro proyectos en cuadrícula de 2×2, cada uno con su repo (y demo o web cuando existen), con filtro por área.
- Español e inglés: elige solo según el idioma del navegador y se puede cambiar con **ES | EN**.

## Cómo está hecho

HTML, CSS y JavaScript en un solo archivo (`index.html`), sin dependencias ni paso de compilación. Las fuentes (Space Grotesk y Silkscreen) vienen de Google Fonts. Se publica con GitHub Pages al hacer `git push`.

- **Accesibilidad:** se maneja con teclado, tiene textos para lectores de pantalla y botones de 32 px o más. Si el sistema pide reducir el movimiento, todo queda quieto y el planeta se mueve solo si lo pedís con ▶. Agregar `?quieto` a la dirección muestra ese modo.
- **Compatibilidad:** sin `color-mix`, `:has` ni CSS anidado, para que el navegador de Instagram la muestre igual.
- **Compartir:** imagen de vista previa de 1200×630 (`img/og.png`), etiquetas Open Graph y Twitter con rutas absolutas, y datos estructurados `Person` (schema.org) para buscadores.

## Para editar

- **Links:** el arreglo `LINKS` en `index.html`.
- **Proyectos:** el arreglo `PROJECTS` (texto en español e inglés, áreas, repo y botones extra).
- **Áreas y sus colores:** el objeto `AREAS`.
- **Mi foto:** guardarla como `img/avatar.jpg`. Reemplaza sola a la silueta.
- **Imagen para compartir e íconos:** `python herramientas/imagenes.py .` (desde esta carpeta, con Pillow) regenera `img/og.png`, `favicon.ico`, `img/favicon-32.png` e `img/apple-touch-icon.png` con el mismo planeta de la página.

Imágenes de los proyectos: capturas propias. Ícono de Spotify: [Simple Icons](https://simpleicons.org) (CC0).
