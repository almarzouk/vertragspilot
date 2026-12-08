import type { Metadata } from 'next';
import { getLocale } from 'next-intl/server';
import { Prose } from '@/components/prose';

export const metadata: Metadata = { title: 'Barrierefreiheit' };

export default async function Barrierefreiheit() {
  const de = (await getLocale()) === 'de';
  return de ? (
    <Prose title="Erklärung zur Barrierefreiheit">
      <p>VertragsPilot soll für alle nutzbar sein und orientiert sich an den Web Content Accessibility Guidelines (WCAG) 2.1 auf Stufe AA.</p>
      <h2>Was wir dafür tun</h2>
      <ul>
        <li>Alle Funktionen sind per Tastatur bedienbar; der Fokus ist immer sichtbar, ein Link springt direkt zum Inhalt.</li>
        <li>Texte und Bedienelemente haben ausreichenden Kontrast (mindestens 4,5:1).</li>
        <li>Formulare haben beschriftete Felder und verständliche Fehlermeldungen.</li>
        <li>Status wird nie nur über Farbe vermittelt, sondern immer auch als Text.</li>
        <li>Die Prüfansicht zeigt die Belegstelle als markierten Text, den auch Screenreader vorlesen.</li>
        <li>Animationen werden reduziert, wenn das Betriebssystem es verlangt.</li>
        <li>Automatische Prüfungen mit axe laufen bei jeder Änderung in der Testpipeline.</li>
      </ul>
      <h2>Bekannte Einschränkungen</h2>
      <p>Hochgeladene Vertragsdateien (PDF) sind so barrierefrei wie die Datei selbst. Gescannte Verträge ohne Textebene können nicht ausgewertet werden und werden als solche markiert.</p>
      <h2>Feedback</h2>
      <p>Wenn Ihnen Barrieren auffallen, schreiben Sie an barrierefreiheit@vertragspilot.example.</p>
    </Prose>
  ) : (
    <Prose title="Accessibility statement">
      <p>VertragsPilot aims to be usable by everyone and follows the Web Content Accessibility Guidelines (WCAG) 2.1 level AA.</p>
      <h2>What we do</h2>
      <ul>
        <li>Everything works with the keyboard; focus is always visible and a link skips to the content.</li>
        <li>Text and controls have sufficient contrast (at least 4.5:1).</li>
        <li>Forms have labelled fields and clear error messages.</li>
        <li>Status is never shown by colour alone.</li>
        <li>The review screen marks the source passage as highlighted text that screen readers read out.</li>
        <li>Animations are reduced when the operating system asks for it.</li>
        <li>Automated axe checks run in the test pipeline on every change.</li>
      </ul>
      <h2>Known limitations</h2>
      <p>Uploaded contract files (PDF) are only as accessible as the file itself. Scanned contracts without a text layer cannot be analysed and are flagged.</p>
      <h2>Feedback</h2>
      <p>If you notice barriers, write to barrierefreiheit@vertragspilot.example.</p>
    </Prose>
  );
}
