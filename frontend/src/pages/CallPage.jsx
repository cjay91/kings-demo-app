import { useState } from "react";
import { Header } from "../components/Header";
import { CallButton } from "../components/CallButton";
import { StatusPill } from "../components/StatusPill";
import { Transcript } from "../components/Transcript";
import { DebugPanel } from "../components/DebugPanel";
import { LanguageSelect } from "../components/LanguageSelect";
import { OutcomeBadge } from "../components/OutcomeBadge";
import { CallStatus, useVoiceAgent } from "../hooks/useVoiceAgent";

const HERO_TEXT = {
  en: {
    eyebrow: "AI Voice Agent",
    subtitle: "Ask a general question, or get routed to the right department",
    hint: "Press the button above to start a call",
  },
  si: {
    eyebrow: "AI හඬ නියෝජිතයා",
    subtitle: "සාමාන්‍ය ප්‍රශ්නයක් අසන්න, හෝ නිවැරදි අංශයට මාරු වන්න",
    hint: "ඇමතුම ආරම්භ කිරීමට ඉහත බොත්තම ඔබන්න",
  },
  ta: {
    eyebrow: "AI குரல் உதவியாளர்",
    subtitle: "ஒரு பொதுவான கேள்வியைக் கேளுங்கள், அல்லது சரியான பிரிவுக்கு மாறுங்கள்",
    hint: "அழைப்பைத் தொடங்க மேலே உள்ள பொத்தானை அழுத்தவும்",
  },
};

export function CallPage() {
  const {
    status,
    errorMessage,
    transcript,
    activeSpeaker,
    needsAudioUnlock,
    lastCallOutcome,
    connect,
    disconnect,
    unlockAudio,
  } = useVoiceAgent();

  const [sttProvider, setSttProvider] = useState("azure");
  const [ttsProvider, setTtsProvider] = useState("gemini");
  const [language, setLanguage] = useState("en");

  const isIdle = status === CallStatus.IDLE || status === CallStatus.ERROR;
  const hero = HERO_TEXT[language] ?? HERO_TEXT.en;

  return (
    <div className="page">
      <Header />

      <main className="hero">
        <p className="hero__eyebrow">{hero.eyebrow}</p>
        <p className="hero__subtitle">{hero.subtitle}</p>

        {isIdle && (
          <LanguageSelect language={language} onLanguageChange={setLanguage} disabled={!isIdle} />
        )}

        <div className="call-panel">
          <CallButton
            status={status}
            onConnect={() => connect({ sttProvider, ttsProvider, language })}
            onDisconnect={disconnect}
          />
          <StatusPill
            status={status}
            activeSpeaker={activeSpeaker}
            errorMessage={errorMessage}
            language={language}
          />
          {isIdle && <p className="call-panel__hint">{hero.hint}</p>}
          {isIdle && <OutcomeBadge call={lastCallOutcome} />}
          {needsAudioUnlock && (
            <button type="button" className="audio-unlock-btn" onClick={unlockAudio}>
              🔊 Tap to enable audio
            </button>
          )}
        </div>

        <DebugPanel
          sttProvider={sttProvider}
          onSttProviderChange={setSttProvider}
          ttsProvider={ttsProvider}
          onTtsProviderChange={setTtsProvider}
          disabled={!isIdle}
        />

        <Transcript messages={transcript} language={language} />
      </main>

      <footer className="footer">
        <p>King&rsquo;s Hospital Colombo — MVP Demo</p>
      </footer>
    </div>
  );
}
