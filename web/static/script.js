document.getElementById("pathForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const pois = document.getElementById("pois").value
    .split("\n").map((line) => line.trim()).filter(Boolean)
    .map((line) => line.split(",").map((v) => parseFloat(v)));
  const body = {
    game: document.getElementById("game").value,
    robot_width: parseFloat(document.getElementById("robotWidth").value),
    robot_length: parseFloat(document.getElementById("robotLength").value),
    start: [parseFloat(document.getElementById("startX").value),
            parseFloat(document.getElementById("startY").value)],
    pois: pois,
  };
  const res = await fetch("/plan", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body),
  });
  const data = await res.json();
  const out = document.getElementById("result");
  if (data.error) {
    out.value = "Error: " + data.error;
  } else {
    out.value = data.length_m + " m, about " + data.time_s + " s, "
      + data.path.length + " points\n"
      + data.path.map((p) => p.x + ", " + p.y).join("\n");
  }
});
