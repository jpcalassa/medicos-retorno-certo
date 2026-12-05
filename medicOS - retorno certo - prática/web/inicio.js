document.getElementById("cartao").addEventListener("submit", (e) => {
  e.preventDefault();
  location.href = "/c/" + encodeURIComponent(document.getElementById("codigo").value.trim());
});
