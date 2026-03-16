/**
 * Webcam + WebSocket: envia frame a cada 5s e exibe resultado do reconhecimento facial.
 */
(function () {
  const INTERVAL_MS = 5000;
  const resultEl = document.getElementById("result");
  const statusEl = document.getElementById("status");
  const resultCardEl = document.querySelector(".result-card");
  const refImgEl = document.getElementById("ref-image");
  const video = document.getElementById("video");
  const canvas = document.getElementById("canvas");
  const ctx = canvas.getContext("2d");
  let ws = null;
  let stream = null;
  let intervalId = null;

  function setLoading(show) {
    if (resultCardEl) resultCardEl.classList.toggle("is-loading", !!show);
  }

  function setStatus(text, isError) {
    statusEl.textContent = text;
    statusEl.classList.toggle("status-error", !!isError);
  }

  function updateResult(data) {
    setLoading(false);
    if (resultCardEl) resultCardEl.classList.remove("has-error", "is-match");
    resultEl.classList.remove("has-error", "is-match");
    if (data.error) {
      resultEl.innerHTML = "<p>" + data.error + "</p>";
      resultEl.classList.add("has-error");
      if (resultCardEl) resultCardEl.classList.add("has-error");
      if (refImgEl) refImgEl.classList.remove("is-visible");
      return;
    }
    const m = data.match_name || "Nenhum";
    const pct =
      data.similarity_pct != null ? data.similarity_pct.toFixed(1) : "—";
    const matched = data.matched ? "Sim" : "Não";
    resultEl.innerHTML =
      "<p><strong>Parece com:</strong> " +
      m +
      "</p>" +
      "<p><strong>Similaridade:</strong> " +
      pct +
      "%</p>" +
      "<p><strong>Match:</strong> " +
      matched +
      "</p>";
    if (data.matched) {
      resultEl.classList.add("is-match");
      if (resultCardEl) resultCardEl.classList.add("is-match");
    }
    if (refImgEl) {
      if (data.matched && data.match_name) {
        refImgEl.querySelector("img").src =
          "/ref/" +
          encodeURIComponent(data.match_name) +
          "?t=" +
          Date.now();
        refImgEl.classList.add("is-visible");
      } else {
        refImgEl.classList.remove("is-visible");
      }
    }
  }

  function connect() {
    const protocol =
      window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = protocol + "//" + window.location.host + "/ws";
    ws = new WebSocket(wsUrl);
    ws.onopen = () =>
      setStatus("Conectado. Analisando a cada " + INTERVAL_MS / 1000 + "s...", false);
    ws.onclose = () => {
      setStatus("Conexão fechada.", true);
      stopCapture();
    };
    ws.onerror = () => setStatus("Erro no WebSocket.", true);
    ws.onmessage = (e) => {
      try {
        const raw = typeof e.data === "string" ? e.data : "";
        const start = raw.indexOf("{");
        const end = raw.lastIndexOf("}") + 1;
        const jsonStr =
          start >= 0 && end > start ? raw.slice(start, end) : raw;
        const data = JSON.parse(jsonStr);
        updateResult(data);
      } catch (err) {
        setLoading(false);
        if (resultCardEl) resultCardEl.classList.add("has-error");
        resultEl.classList.add("has-error");
        resultEl.innerHTML =
          "<p>Resposta inválida: " + (e.data || "").slice(0, 80) + "</p>";
      }
    };
  }

  function startCapture() {
    if (intervalId) return;
    intervalId = setInterval(() => {
      if (
        !video.srcObject ||
        !ws ||
        ws.readyState !== WebSocket.OPEN
      )
        return;
      setLoading(true);
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      ctx.drawImage(video, 0, 0);
      const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
      const base64 = dataUrl.split(",")[1];
      ws.send(JSON.stringify({ image: base64 }));
    }, INTERVAL_MS);
  }

  function stopCapture() {
    if (intervalId) {
      clearInterval(intervalId);
      intervalId = null;
    }
  }

  navigator.mediaDevices
    .getUserMedia({ video: true })
    .then(function (mediaStream) {
      stream = mediaStream;
      video.srcObject = stream;
      video.onloadedmetadata = () => {
        connect();
        startCapture();
      };
    })
    .catch(function (err) {
      setStatus("Erro ao acessar câmera: " + err.message, true);
    });

  window.addEventListener("beforeunload", () => {
    stopCapture();
    if (stream) stream.getTracks().forEach((t) => t.stop());
    if (ws) ws.close();
  });
})();
