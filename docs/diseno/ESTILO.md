# Estilo del HUD

Referencia visual: `docs/diseno/maqueta/pantalla-una-ventana.dc.html` y el lienzo https://claude.ai/artifact/ELeYMBvKMh4V1mG5upPsDs

## Colores

| Uso | Color |
|---|---|
| Fondo (espacio oscuro con estrellas finas) | `#04070D` |
| Acento (cian) | `#7FE7EE` |
| Texto | `#DCE9F2` |
| Texto secundario | `#8FA6B6` |
| Texto apagado | `#6F8596` |
| Hecho | `#5FD39A` |
| Atención | `#F2B45A` |
| Superficies de tarjeta | `rgba(127,231,238,0.05)` a `0.16` |

## Letras

- Títulos grandes: Space Grotesk.
- Texto: Inter.
- Etiquetas pequeñas tipo terminal: JetBrains Mono, 10–11 px, mayúsculas, espaciado ancho (`01 // PARTE`, `PENSANDO`).
- Sin títulos grandes en los paneles: etiquetas pequeñas.

## Paneles y botones

- Sin fondos opacos ni bordes gruesos.
- Borde fino con reflejo: degradado de 1 px que brilla arriba a la izquierda, se difumina en el centro y vuelve abajo a la derecha.
- Botón principal: fondo cian y texto oscuro. Secundario: tono gris suave, sin borde.
- Botones de al menos 44 px de alto.

## Cerebro

- Esfera 3D en WebGL de ~420 neuronas (300 en la superficie, 120 en una nube interior) unidas por líneas finas. Las de delante brillan y son más grandes; las de detrás se quedan al 18 % de brillo.
- Núcleo central que respira cada 4 s y anillos que giran lentos.
- Sin agentes ni «+» alrededor.
- En espera, calmado: 6 °/s y un destello cada 8 s. Pensando o trabajando, se acelera: 24 °/s y un destello cada 1,8 s. El cambio es gradual (~1 s).
- Con «reducir movimiento», un fotograma fijo. Sin WebGL, el SVG plano.

## Movimiento

- Ritmo común de 4 s para todo lo que late o se repite.
- Entradas suaves desde abajo (0,7 s).
- Todo se detiene si el sistema pide reducir el movimiento.
