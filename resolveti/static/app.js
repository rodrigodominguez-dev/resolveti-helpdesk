"use strict";
for (const input of document.querySelectorAll("[data-count]")) {
  const status = document.getElementById(input.dataset.count);
  if (!status) continue;
  const update = () => { status.textContent = input.value.length + " / " + input.maxLength + " caracteres"; };
  input.addEventListener("input", update);
  update();
}
