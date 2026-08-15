import { useEffect, useRef } from "react";

const LABELS = {
  en: { you: "You", agent: "Agent", empty: "The conversation will appear here — start talking." },
  si: { you: "ඔබ", agent: "නියෝජිතයා", empty: "සංවාදය මෙහි දිස්වේ — කතාබහ ආරම්භ කරන්න." },
  ta: { you: "நீங்கள்", agent: "முகவர்", empty: "உரையாடல் இங்கே தோன்றும் — பேச ஆரம்பிக்கவும்." },
};

export function Transcript({ messages, language = "en" }) {
  const scrollRef = useRef(null);
  const labels = LABELS[language] ?? LABELS.en;

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages.length]);

  if (messages.length === 0) {
    return (
      <div className="transcript transcript--empty">
        <p>{labels.empty}</p>
      </div>
    );
  }

  return (
    <div className="transcript" ref={scrollRef}>
      {messages.map((msg) => (
        <div key={msg.id} className={`transcript__bubble transcript__bubble--${msg.speaker}`}>
          <span className="transcript__label">{msg.speaker === "patient" ? labels.you : labels.agent}</span>
          <p>{msg.text}</p>
        </div>
      ))}
    </div>
  );
}
