window.VoiceShield = {
  recognition: null,
  isListening: false,

  speak(text, lang = "en-IN") {
    if (!("speechSynthesis" in window)) {
      alert("Voice readout is not supported in this browser.");
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang;
    utterance.rate = 0.96;

    // Pick best matching Hindi or Indian English voice if installed
    const voices = window.speechSynthesis.getVoices();
    const match = voices.find((v) => v.lang.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
    if (match) utterance.voice = match;

    window.speechSynthesis.speak(utterance);
  },

  stopSpeaking() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  },

  toggleVoiceInput(targetTextarea, btnEl, statusEl) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      alert("Voice typing requires Chrome or Edge browser.");
      return;
    }

    if (this.isListening && this.recognition) {
      this.recognition.stop();
      return;
    }

    this.recognition = new SpeechRec();
    this.recognition.lang = "en-IN";
    this.recognition.interimResults = false;
    this.recognition.maxAlternatives = 1;

    this.recognition.onstart = () => {
      this.isListening = true;
      btnEl.classList.add("voice-recording");
      if (statusEl) statusEl.textContent = "Listening... speak the SMS or caller's message.";
    };

    this.recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      targetTextarea.value = targetTextarea.value
        ? `${targetTextarea.value.trim()} ${transcript}`
        : transcript;
    };

    this.recognition.onerror = (event) => {
      if (statusEl) statusEl.textContent = `Voice error: ${event.error}`;
    };

    this.recognition.onend = () => {
      this.isListening = false;
      btnEl.classList.remove("voice-recording");
      if (statusEl && statusEl.textContent.startsWith("Listening")) {
        statusEl.textContent = "Voice captured. Tap 'Scan Now' to check risk.";
      }
    };

    this.recognition.start();
  },
};
