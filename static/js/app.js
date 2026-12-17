/* Small progressive enhancements. Every page still works without JavaScript. */
(function () {
  "use strict";

  // 1) Focus the error summary so screen readers and keyboard users land on it.
  var errors = document.getElementById("form-errors");
  if (errors) { errors.focus(); }

  // 2) Prevent double submits and show progress.
  document.querySelectorAll("form[data-loading-form]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var btn = form.querySelector("button[type=submit]");
      if (btn && !btn.disabled) {
        btn.dataset.original = btn.textContent;
        btn.textContent = btn.dataset.loadingText || "Enviando...";
        // Disable after the browser has collected the form data.
        setTimeout(function () { btn.disabled = true; }, 0);
      }
    });
  });
  // 2b) Show / hide password buttons.
  document.querySelectorAll("input[type=password]").forEach(function (input) {
    var wrap = document.createElement("div");
    wrap.className = "pw-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pw-toggle";
    btn.textContent = "Mostrar";
    btn.setAttribute("aria-label", "Mostrar u ocultar la contraseña");
    btn.addEventListener("click", function () {
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.textContent = show ? "Ocultar" : "Mostrar";
    });
    wrap.appendChild(btn);
  });
  // 3) Photo picker: drag and drop, previews, and early validation (server still validates).
  var zone = document.querySelector("[data-dropzone]");
  if (!zone) { return; }
  var input = zone.querySelector("input[type=file]");
  var list = document.querySelector("[data-previews]");
  var errorBox = document.querySelector("[data-photo-error]");
  var MAX_FILES = 5, MAX_BYTES = 5 * 1024 * 1024;
  var files = [];

  function showError(msg) {
    errorBox.textContent = msg || "";
    errorBox.hidden = !msg;
  }

  function sync() {
    var dt = new DataTransfer();
    files.forEach(function (f) { dt.items.add(f); });
    input.files = dt.files;
  }

  function render() {
    list.innerHTML = "";
    files.forEach(function (file, index) {
      var li = document.createElement("li");
      var img = document.createElement("img");
      img.alt = "Vista previa de " + file.name;
      img.src = URL.createObjectURL(file);
      img.onload = function () { URL.revokeObjectURL(img.src); };
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preview-remove";
      btn.setAttribute("aria-label", "Quitar " + file.name);
      btn.textContent = "×";
      btn.addEventListener("click", function () {
        files.splice(index, 1);
        sync(); render(); showError("");
      });
      li.appendChild(img); li.appendChild(btn);
      list.appendChild(li);
    });
  }

  function addFiles(incoming) {
    var problems = [];
    Array.prototype.forEach.call(incoming, function (f) {
      var duplicate = files.some(function (g) {
        return g.name === f.name && g.size === f.size && g.lastModified === f.lastModified;
      });
      if (duplicate) { return; }
      if (!f.type || f.type.indexOf("image/") !== 0) { problems.push("«" + f.name + "» no es una imagen."); return; }
      if (f.size > MAX_BYTES) { problems.push("«" + f.name + "» supera 5 MB."); return; }
      if (files.length >= MAX_FILES) { problems.push("Solo puede adjuntar " + MAX_FILES + " fotos."); return; }
      files.push(f);
    });
    sync(); render();
    showError(problems.join(" "));
  }

  input.addEventListener("change", function () {
    // The native picker replaces the selection, so keep our own list and add the new files to it.
    var picked = Array.prototype.slice.call(input.files);
    addFiles(picked);
  });

  ["dragenter", "dragover"].forEach(function (evt) {
    zone.addEventListener(evt, function (e) { e.preventDefault(); zone.classList.add("is-over"); });
  });
  ["dragleave", "drop"].forEach(function (evt) {
    zone.addEventListener(evt, function (e) { e.preventDefault(); zone.classList.remove("is-over"); });
  });
  zone.addEventListener("drop", function (e) {
    if (e.dataTransfer && e.dataTransfer.files.length) { addFiles(e.dataTransfer.files); }
  });
})();
