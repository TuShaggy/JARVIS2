/* Markdown básico para las respuestas de JARVIS: párrafos, negrita, cursiva, listas y código.
   Seguridad: el texto de la IA solo entra con createTextNode y textContent; las etiquetas, clases y atributos
   son siempre fijos de aquí. No se generan enlaces. */
const Markdown = (() => {
  const VALLA = /^(\s*)(`{3,})([^`]*)$/;  // con más acentos graves en la línea es código en línea, no un bloque
  const ELEMENTO = /^\s*(?:[-*+]|(\d+)[.)])\s+(.*)$/;
  // un * pegado a una letra, número o / no es formato (2*3, 2**10, dist/*); los (?<!`) evitan un cuelgue con muchos acentos
  const MARCAS = /(?<!`)(`+)(?!`)([\s\S]*?[^`])\1(?!`)|(?<![\p{L}\p{N}\/*])\*\*(?=\S)([\s\S]*?\S)\*\*(?![\p{L}\p{N}])|(?<![\p{L}\p{N}\/*])\*(?=[^\s*])([^*]*?[^\s*])\*(?![\p{L}\p{N}*])|(?<![\p{L}\p{N}_])_(?=[^\s_])([^_]*?[^\s_])_(?![\p{L}\p{N}_])/u;
  const CLAVES = "and|as|async|await|break|case|catch|class|const|continue|def|default|del|do|elif|else|enum|except|export|extends|False|false|finally|fn|for|from|func|function|if|import|in|interface|is|lambda|let|match|new|None|not|null|or|pass|public|private|raise|return|SELECT|FROM|WHERE|self|static|struct|switch|this|throw|True|true|try|type|undefined|var|void|while|with|yield";

  const crear = (etiqueta, clase, texto) => {
    const nodo = document.createElement(etiqueta);
    if (clase) nodo.className = clase;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
  };

  function enLinea(destino, texto, palabra) {
    for (let m; (m = MARCAS.exec(texto)); texto = texto.slice(m.index + m[0].length)) {
      palabra(destino, texto.slice(0, m.index));
      if (m[1]) destino.append(crear("code", "", m[2]));
      else {
        const nodo = crear(m[3] ? "strong" : "em");
        enLinea(nodo, m[3] || m[4] || m[5], palabra);
        destino.append(nodo);
      }
    }
    palabra(destino, texto);
  }

  // shortcut: un solo resaltador para todos los lenguajes, también en la vista de código; afinar si se lee mal
  function colorear(destino, codigo, lenguaje) {
    const comentario = /^(py|python|sh|bash|shell|powershell|ps1|ya?ml|toml|ruby|rb|r)$/i.test(lenguaje) ? "#.*"
      : /^(sql|lua)$/i.test(lenguaje) ? "--.*"
      : /^(html|xml|svg)$/i.test(lenguaje) ? "<!--[\\s\\S]*?-->"
      : "\\/\\/.*|\\/\\*[\\s\\S]*?\\*\\/";
    const piezas = new RegExp(`(${comentario})|("""[\\s\\S]*?"""|"(?:\\\\.|[^"\\\\\\n])*"|'(?:\\\\.|[^'\\\\\\n])*'|\`(?:\\\\.|[^\`\\\\])*\`)|\\b(\\d+(?:\\.\\d+)?)\\b|\\b(${CLAVES})\\b`, "g");
    let hasta = 0;
    for (const m of codigo.matchAll(piezas)) {
      destino.append(codigo.slice(hasta, m.index), crear("span", m[1] ? "tk-com" : m[2] ? "tk-txt" : m[3] ? "tk-num" : "tk-key", m[0]));
      hasta = m.index + m[0].length;
    }
    destino.append(codigo.slice(hasta));
  }

  function bloque(lineas, nombre) {
    const codigo = lineas.join("\n");
    const lenguaje = (nombre.match(/^[\w+#-]{1,20}$/) || [""])[0];
    const caja = crear("div", "codigo"), barra = crear("div", "codigo-barra"), pre = crear("pre");
    const ver = crear("button", "", "Ver"), copiar = crear("button", "", "Copiar");
    ver.type = copiar.type = "button";
    ver.setAttribute("aria-expanded", "false");
    pre.hidden = true;
    pre.tabIndex = 0;
    const dentro = crear("code");
    colorear(dentro, codigo, lenguaje);
    pre.append(dentro);
    const cuantas = lineas.length === 1 ? "1 línea" : `${lineas.length} líneas`;
    barra.append(crear("span", "", ["Código", lenguaje, cuantas].filter(Boolean).join(" · ")), ver, copiar);
    caja.append(barra, pre);
    ver.onclick = () => {
      pre.hidden = !pre.hidden;
      ver.textContent = pre.hidden ? "Ver" : "Ocultar";
      ver.setAttribute("aria-expanded", String(!pre.hidden));
      if (!pre.hidden) caja.scrollIntoView({ block: "nearest" });
    };
    let vuelve = 0;
    const avisar = (texto, tipo) => {
      clearTimeout(vuelve);
      copiar.textContent = texto;
      copiar.dataset.tipo = tipo;
      vuelve = setTimeout(() => { copiar.textContent = "Copiar"; delete copiar.dataset.tipo; }, 1500);
    };
    copiar.onclick = async () => {
      try { await navigator.clipboard.writeText(codigo); avisar("Copiado", "hecho"); }
      catch { avisar("No se pudo", "fallo"); }
    };
    return caja;
  }

  /* Añade a `destino` el texto ya formateado. `palabra(nodo, trozo)` pone el texto corriente (el HUD lo anima). */
  function pintar(destino, texto, palabra) {
    const lineas = texto.split(/\r?\n/);
    let parrafo = null, lista = null;
    for (let i = 0; i < lineas.length; i++) {
      const linea = lineas[i];
      const valla = linea.match(VALLA);
      if (valla) {
        const [, sangria, marca, info] = valla, dentro = [];
        const cierra = new RegExp(`^\\s*\`{${marca.length},}\\s*$`);  // solo una valla igual o más larga
        while (++i < lineas.length && !cierra.test(lineas[i])) dentro.push(lineas[i].replace(new RegExp(`^ {0,${sangria.length}}`), ""));
        destino.append(bloque(dentro, info.trim().split(/\s+/)[0]));
        parrafo = lista = null;
        continue;
      }
      if (!linea.trim()) { parrafo = null; continue; }
      const elemento = linea.match(ELEMENTO);
      const tipo = elemento && (elemento[1] ? "OL" : "UL");
      // una lista numerada que no empieza en 1 se deja como texto: el número no puede ir en un atributo
      if (elemento && (lista?.tagName === tipo || tipo === "UL" || Number(elemento[1]) === 1)) {
        if (lista?.tagName !== tipo) destino.append(lista = crear(tipo.toLowerCase()));
        const li = crear("li");
        enLinea(li, elemento[2], palabra);
        lista.append(li);
        parrafo = null;
        continue;
      }
      if (lista && !parrafo && /^\s/.test(linea)) {  // sigue el último elemento
        palabra(lista.lastChild, " ");
        enLinea(lista.lastChild, linea.trim(), palabra);
        continue;
      }
      lista = null;
      if (!parrafo) destino.append(parrafo = crear("p"));
      else parrafo.append(crear("br"));
      enLinea(parrafo, linea.replace(/^#{1,6}\s+/, ""), palabra);
    }
  }

  return { pintar, colorear };
})();
