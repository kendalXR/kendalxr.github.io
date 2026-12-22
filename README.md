<p align="center">
  <a href="https://kendalxr.github.io"><img src="img/readme/escritorio.webp" width="100%" alt="La portada de la página: Daniel Lozano a la izquierda y, a la derecha, el planeta en pixel art a medio terraformar sobre un cielo negro con estrellas. Abajo, los links."></a>
</p>

<h1 align="center">Daniel Lozano · KendalXR</h1>

<p align="center">
  Mi página de links y proyectos: <b><a href="https://kendalxr.github.io">kendalxr.github.io</a></b><br>
  Aprendiendo IA en AWS · XR en Meta Quest 3 · Santa Cruz, Bolivia
</p>

## Los proyectos

<table>
<tr>
<td width="50%"><a href="https://github.com/kendalxr/LOTO"><img src="img/portadas/loto.webp" width="100%" alt="Portada de LOTO XR: una prensa en 3D y un candado, con los cuatro pasos del bloqueo"></a></td>
<td width="50%"><a href="https://github.com/kendalxr/Walkback"><img src="img/portadas/walkback.webp" width="100%" alt="Portada de Walkback: Marte en pixel art con una caminata de ida y vuelta y el veredicto VIABLE"></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/kendalxr/ventana-desecacion"><img src="img/portadas/ventana.webp" width="100%" alt="Portada de Ventana de desecación: una pulverizadora con el botalón abierto, la torre meteorológica detrás y las 13 horas de un día, tres de ellas aptas"></a></td>
<td width="50%"><a href="https://github.com/kendalxr/silo-seguro-ieee-upb"><img src="img/portadas/silo.webp" width="100%" alt="Portada de Silo Seguro: la maqueta del silo con sensores y un Meta Quest 3 que mira adentro"></a></td>
</tr>
</table>

## Ventana de desecación en 3D

<p align="center"><a href="https://kendalxr.github.io/#ventana-3d"><img src="img/readme/ventana-3d.webp" width="100%" alt="Un día en la parcela, de las 6 a las 18: llueve hasta las 8, el viento sopla fuerte al mediodía y a las 16 la máquina abre el botalón y empieza a aplicar"></a></p>

**[Abrir la escena](https://kendalxr.github.io/#ventana-3d)**: el 15/06/2026 hora por hora, con three.js. Se gira, se acerca y se recorre el día con la barra.

- **Lo que es dato:** viento, dirección, lluvia, temperatura y humedad de la estación de Viru Viru, con la regla de [ventana-desecacion](https://github.com/kendalxr/ventana-desecacion). Una hora es apta si cumple las tres condiciones: 6 h sin lluvia, viento de 3 a 12 km/h a 2 m y Delta T de 2 a 10. Ese día fueron tres de trece.
- **Lo que responde al dato:** el anemómetro gira a la velocidad medida, la veleta marca la dirección, la manga levanta un paño cada 3 nudos y llueve en las horas en que llovió. El sol está en su posición real para esa fecha y ese lugar.
- **Lo que es ilustrativo:** el lote, la máquina y las malezas que se secan al instante (en el campo tardan días).
- **Los modelos** se generan con código en Blender y salen en `3d/ventana.glb`, en metros y con las piezas móviles separadas. Está comprimido con meshopt: para usarlo en Unity hace falta glTFast con su paquete de meshopt, o exportar uno sin comprimir con `ventana3d.py --glb`.

## Qué se mueve

<img src="img/readme/planeta.gif" align="right" width="300" alt="El planeta en pixel art pasa de Marte a habitable: aparecen el agua, el verde y las nubes">

- **El planeta** se terraforma solo, de Marte a habitable. Está dibujado en un `canvas` de 100×80 px y escalado sin suavizar. Se puede agarrar y hacer girar.
- **Las portadas** son las de los README (la de Ventana de desecación se hizo para esta página) y cada una tiene lo suyo: el astronauta va y vuelve al hábitat, los cuatro pasos del bloqueo se prenden en orden, el visor barre el silo y el día avanza hora por hora en Viru Viru.
- **Las tarjetas** aparecen deshaciéndose de un velo de píxeles y, al filtrar por área, viajan a su lugar nuevo. Al tocar una se abre la portada completa con las otras imágenes del proyecto (flechas, dedo o teclado).
- **La frase** debajo del nombre se escribe sola, un pulso recorre el stack y en el pie una nave viaja de la Tierra a Marte.
- **El cielo** titila y tiene profundidad: al deslizar, las estrellas cercanas se mueven más.
- **La luz** sale de las imágenes: el planeta ilumina la portada (naranja en Marte, celeste cuando es habitable) y cada tarjeta toma el color de su portada.

<br clear="right">

<p align="center"><img src="img/readme/proyectos.webp" width="66%" alt="La sección de proyectos en la computadora, con LOTO XR y Walkback"> <img src="img/readme/telefono.webp" width="32%" alt="La página en el teléfono: la portada y las cuatro tarjetas en 2×2"></p>

## Cómo está hecho

HTML, CSS y JavaScript en un solo archivo (`index.html`), sin dependencias ni paso de compilación. La única excepción es la escena 3D, en `3d/`: usa three.js y se descarga (unos 1,7 MB) recién cuando alguien la abre. Las fuentes (Space Grotesk y Silkscreen) vienen de Google Fonts. Se publica con GitHub Pages al hacer `git push`.

- **Accesibilidad:** se maneja con teclado y tiene textos para lectores de pantalla. El botón ⏸ frena todo lo que se mueve solo. Si el sistema pide reducir el movimiento, la página queda quieta y el planeta se mueve solo si lo pedís con ▶. Agregar `?quieto` a la dirección muestra ese modo.
- **Rendimiento:** un solo bucle a 30 cuadros por segundo; el planeta, las portadas, el stack y la nave se frenan cuando no están en pantalla.
- **Compatibilidad:** sin `color-mix`, `:has` ni CSS anidado, para que el navegador de Instagram la muestre igual. Si el navegador no tiene `<dialog>`, tocar una portada abre la imagen; si no tiene WebGL, en lugar de la escena 3D se ve la portada.
- **Idiomas:** español e inglés. Elige solo según el navegador y se puede cambiar con **ES | EN**.
- **Compartir:** imagen de vista previa de 1200×630 (`img/og.png`), etiquetas Open Graph y Twitter con rutas absolutas, y datos estructurados `Person` (schema.org) para buscadores.

## Para editar

| Qué | Dónde |
|---|---|
| Links | el arreglo `LINKS` en `index.html` |
| Proyectos | el arreglo `PROJECTS`: texto en español e inglés, áreas, repo, botones extra, color de la portada (`c`), imágenes del visor (`ver`) y lo que se anima (`fx`) |
| Colores de la página | las variables de `:root`: negro, blanco y un solo acento (`--aqua`) |
| La escena 3D | `3d/ventana.js`: los datos de cada hora (`HORAS`), los textos (`TX`) y las vistas de cámara (`VISTAS`) |
| Áreas y sus colores | el objeto `AREAS` |
| Stack | el arreglo `STACK` |
| Frases que se escriben solas | `frases`, dentro de `TX` |
| Mi foto | `img/avatar.jpg`; si falta, aparece una silueta |

Los scripts necesitan Python con Pillow y se corren desde esta carpeta:

- `python herramientas/portadas.py .` baja de nuevo las portadas de los README y regenera `img/portadas/`, `img/arte/` (el recorte de las tarjetas) e `img/galeria/`. La de Ventana de desecación la arma con los renders de `herramientas/render/` y los datos de su pitch.
- `python herramientas/ventana3d.py` modela la parcela, la pulverizadora y la torre, y exporta el `.glb` o los renders. Necesita Blender como módulo de Python (`bpy`); los comandos están al principio del archivo.
- `python herramientas/imagenes.py .` regenera `img/og.png` y los íconos con el mismo planeta de la página.

`img/desecacion.jpg` también se usa en el README de mi perfil: no moverla ni borrarla.

## Créditos

Imágenes de los proyectos: propias. Escena 3D: [three.js](https://threejs.org) y [meshoptimizer](https://github.com/zeux/meshoptimizer), con licencia MIT. Mapa de relieve de Ventana de desecación: Terrarium / SRTM, mapa © [OpenStreetMap](https://www.openstreetmap.org/copyright) y observaciones METAR de Viru Viru (Iowa Environmental Mesonet). Ícono de Spotify: [Simple Icons](https://simpleicons.org) (CC0).
