import { CallStatus } from "../hooks/useVoiceAgent";

const LABELS = {
  en: {
    [CallStatus.IDLE]: "Not connected",
    [CallStatus.CONNECTING]: "Connecting...",
    [CallStatus.CONNECTED]: "Connected — speak now",
    [CallStatus.ERROR]: "An error occurred",
    agentSpeaking: "Agent is speaking...",
    youSpeaking: "You're speaking...",
  },
  si: {
    [CallStatus.IDLE]: "සම්බන්ධ වී නැත",
    [CallStatus.CONNECTING]: "සම්බන්ධ වෙමින්...",
    [CallStatus.CONNECTED]: "සම්බන්ධයි — කතා කරන්න",
    [CallStatus.ERROR]: "දෝෂයක් සිදු විය",
    agentSpeaking: "නියෝජිතයා කතා කරයි...",
    youSpeaking: "ඔබ කතා කරමින්...",
  },
  ta: {
    [CallStatus.IDLE]: "இணைக்கப்படவில்லை",
    [CallStatus.CONNECTING]: "இணைக்கிறது...",
    [CallStatus.CONNECTED]: "இணைக்கப்பட்டது — பேசுங்கள்",
    [CallStatus.ERROR]: "பிழை ஏற்பட்டது",
    agentSpeaking: "முகவர் பேசுகிறார்...",
    youSpeaking: "நீங்கள் பேசுகிறீர்கள்...",
  },
};

export function StatusPill({ status, activeSpeaker, errorMessage, language = "en" }) {
  const labels = LABELS[language] ?? LABELS.en;

  if (status === CallStatus.ERROR) {
    return (
      <div className="status-pill status-pill--error">
        <span className="status-pill__dot" />
        {labels[status]}
        {errorMessage && <span className="status-pill__detail">({errorMessage})</span>}
      </div>
    );
  }

  let label = labels[status];
  if (status === CallStatus.CONNECTED && activeSpeaker === "agent") {
    label = labels.agentSpeaking;
  } else if (status === CallStatus.CONNECTED && activeSpeaker === "patient") {
    label = labels.youSpeaking;
  }

  return (
    <div className={`status-pill status-pill--${status}`}>
      <span className="status-pill__dot" />
      {label}
    </div>
  );
}
