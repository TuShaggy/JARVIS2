const $ = (id) => document.getElementById(id);

{  // baldosa de ruido: puntos blancos y negros con opacidad 2/255
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d"), img = g.createImageData(128, 128);
  for (let i = 0; i < img.data.length; i += 4) { img.data.fill(Math.random() < 0.5 ? 0 : 255, i, i + 3); img.data[i + 3] = 2; }
  g.putImageData(img, 0, 0);
  $("grano").style.backgroundImage = `url(${c.toDataURL()})`;
}
