const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "si", label: "සිංහල" },
  { value: "ta", label: "தமிழ்" },
];

/**
 * The MVP proposal's most visible scope decision (Section 2/6): the caller
 * chooses a language at the opening prompt rather than the agent guessing.
 * Shown only while idle -- selection is read once at connect() time (sent
 * as participant metadata, see useVoiceAgent.js), so it's locked once a
 * call starts, same granularity as the STT/TTS provider pickers in
 * DebugPanel.jsx.
 */
export function LanguageSelect({ language, onLanguageChange, disabled }) {
  return (
    <div className="language-select" role="radiogroup" aria-label="Choose a language">
      {LANGUAGES.map((opt) => (
        <button
          key={opt.value}
          type="button"
          role="radio"
          aria-checked={language === opt.value}
          className={`language-select__option ${
            language === opt.value ? "language-select__option--active" : ""
          }`}
          disabled={disabled}
          onClick={() => onLanguageChange(opt.value)}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
