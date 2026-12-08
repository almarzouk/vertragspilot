import type { Metadata } from 'next';
import { getLocale } from 'next-intl/server';
import { FictionNote, Prose } from '@/components/prose';

export const metadata: Metadata = { title: 'Datenschutzerklärung' };

const DE = (
  <>
    <h2>1. Verantwortlicher und Auftragsverarbeitung</h2>
    <p>
      Verantwortlich für diese Website ist die im Impressum genannte (fiktive) VertragsPilot Software GmbH. Für die Vertragsdaten ist jeweils das Unternehmen
      verantwortlich, das VertragsPilot nutzt. VertragsPilot verarbeitet diese Daten in dessen Auftrag nach Art. 28 DSGVO.
    </p>
    <h2>2. Welche Daten verarbeitet werden</h2>
    <ul>
      <li>Konten der Mitarbeitenden: Name, geschäftliche E-Mail-Adresse, Rolle, Abteilung, Zeitpunkt der letzten Anmeldung</li>
      <li>Verträge und Anlagen (PDF oder DOCX bis 15 MB), daraus gelesener Text, bestätigte Vertragsdaten, Fristen, Risiken und Kommentare</li>
      <li>Ansprechpersonen bei Vertragspartnern: Name, Funktion, geschäftliche Kontaktdaten</li>
      <li>Ein Protokoll aller Änderungen und Entscheidungen (wer, was, wann; IP-Adressen gekürzt)</li>
    </ul>
    <p>Rechtsgrundlage ist Art. 6 Abs. 1 lit. b und lit. f DSGVO (Vertragsverwaltung, Nachweis von Entscheidungen) sowie § 26 BDSG für Beschäftigtendaten.</p>
    <h2>3. Wer die Daten sieht</h2>
    <p>
      Jedes Unternehmen ist vollständig von anderen getrennt. Innerhalb eines Unternehmens sehen Vertragsverantwortliche nur die Verträge ihrer Abteilung und
      ausdrücklich freigegebene Verträge. Die Rechtsabteilung, die Geschäftsführung und die Administration sehen alle Verträge ihres Unternehmens. Es gibt keinen
      Plattform-Zugang, der in Unternehmen hineinsehen kann.
    </p>
    <h2>4. Automatische Auswertung (KI)</h2>
    <p>
      Vorschläge für Vertragsdaten und Antworten auf Fragen werden aus dem Vertragstext erzeugt. Ist ein externer Sprachdienst eingeschaltet, werden nur die dafür
      nötigen Textauszüge übertragen; die Nutzung ist pro Tag und Monat begrenzt und wird protokolliert. Ohne diesen Dienst arbeitet VertragsPilot mit einem
      regelbasierten Verfahren auf dem eigenen Server. Es werden keine Entscheidungen mit rechtlicher Wirkung automatisch getroffen (Art. 22 DSGVO): jeder
      Vorschlag wird von einem Menschen bestätigt oder korrigiert.
    </p>
    <h2>5. Speicherdauer</h2>
    <p>
      Beendete Verträge werden nach den gesetzlichen Aufbewahrungsfristen (§ 257 HGB, § 147 AO, in der Regel sechs oder zehn Jahre ab Ende des Kalenderjahres)
      zur Löschung vorgeschlagen. Konten ausgeschiedener Mitarbeitender werden auf Antrag anonymisiert; Protokolleinträge bleiben ohne Personenbezug erhalten.
    </p>
    <h2>6. Cookies</h2>
    <p>
      Wir verwenden nur technisch notwendige Cookies: zwei für die Anmeldung (httpOnly, nicht per JavaScript lesbar) und eines für die gewählte Sprache. Es gibt
      kein Tracking, keine Analyse-Dienste und keine Schriftarten von fremden Servern. Deshalb ist kein Einwilligungsbanner nötig.
    </p>
    <h2>7. Hosting</h2>
    <p>Die Anwendung und die Datenbank laufen auf einem Server in Deutschland. Verbindungen sind per TLS verschlüsselt.</p>
    <h2>8. Ihre Rechte</h2>
    <p>
      Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung, Datenübertragbarkeit und Widerspruch (Art. 15 bis 21 DSGVO) sowie das Recht auf
      Beschwerde bei einer Aufsichtsbehörde, in Baden-Württemberg beim Landesbeauftragten für den Datenschutz und die Informationsfreiheit. Die Administration
      Ihres Unternehmens kann eine Auskunft als Datei erstellen und Konten anonymisieren.
    </p>
  </>
);

const EN = (
  <>
    <h2>1. Controller and processing on behalf</h2>
    <p>
      The (fictitious) VertragsPilot Software GmbH named in the legal notice is responsible for this website. Each company that uses VertragsPilot is the
      controller for its contract data; VertragsPilot processes it on its behalf under Art. 28 GDPR.
    </p>
    <h2>2. What data is processed</h2>
    <ul>
      <li>Staff accounts: name, business email, role, department, time of last sign-in</li>
      <li>Contracts and attachments (PDF or DOCX up to 15 MB), the text read from them, confirmed contract data, deadlines, risks and comments</li>
      <li>Contacts at counterparties: name, function, business contact details</li>
      <li>A log of all changes and decisions (who, what, when; IP addresses shortened)</li>
    </ul>
    <p>The legal basis is Art. 6(1)(b) and (f) GDPR and § 26 BDSG for employee data.</p>
    <h2>3. Who sees the data</h2>
    <p>
      Every company is fully separated from the others. Within a company, contract owners see only their department&apos;s contracts and contracts shared with them.
      Legal, management and administrators see all contracts of their company. There is no platform account that can look into companies.
    </p>
    <h2>4. Automated analysis (AI)</h2>
    <p>
      Suggestions and answers are generated from the contract text. If an external language service is enabled, only the necessary text excerpts are sent; usage
      is capped per day and month and logged. Without it, VertragsPilot uses a rule-based method on its own server. No decisions with legal effect are taken
      automatically (Art. 22 GDPR): a person confirms or corrects every suggestion.
    </p>
    <h2>5. Retention</h2>
    <p>
      Ended contracts are proposed for deletion after the statutory retention periods (§ 257 HGB, § 147 AO, usually six or ten years from the end of the calendar
      year). Accounts of former staff are anonymised on request; log entries remain without personal reference.
    </p>
    <h2>6. Cookies</h2>
    <p>Only technically necessary cookies: two for sign-in (httpOnly) and one for the language. No tracking, no analytics, no third-party fonts, so no consent banner is needed.</p>
    <h2>7. Hosting</h2>
    <p>The application and database run on a server in Germany. Connections are TLS encrypted.</p>
    <h2>8. Your rights</h2>
    <p>
      You have the right of access, rectification, erasure, restriction, portability and objection (Art. 15–21 GDPR) and the right to complain to a supervisory
      authority. Your company&apos;s administrators can export your data and anonymise accounts.
    </p>
  </>
);

export default async function Datenschutz() {
  const de = (await getLocale()) === 'de';
  return (
    <Prose title={de ? 'Datenschutzerklärung' : 'Privacy policy'}>
      <FictionNote de={de} />
      {de ? DE : EN}
    </Prose>
  );
}
