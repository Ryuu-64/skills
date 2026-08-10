export function SettingsPanel({ user, onSave }) {
  return <form aria-label="settings"><button onClick={onSave}>Save</button></form>;
}
