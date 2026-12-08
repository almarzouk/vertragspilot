'use client';

import { AlertTriangle, CalendarClock, FileSearch, MessageSquareText, ShieldCheck, Stamp } from 'lucide-react';
import { DEMO } from '@/components/chrome';
import { DemoLogins } from '@/components/demo-logins';
import { Card, LinkButton } from '@/components/ui';
import { useL } from '@/lib/i18n';

export default function Landing() {
  const L = useL();
  const features = [
    { icon: FileSearch, t: L('Felder mit Quelle', 'Fields with sources'), d: L('Vertragspartner, Laufzeit, Kündigungsfrist und Wert werden vorgeschlagen, jeweils mit Zitat und Seitenzahl. Ein Mensch bestätigt oder korrigiert.', 'Counterparty, term, notice period and value are suggested, each with a quote and page number. A person confirms or corrects.') },
    { icon: CalendarClock, t: L('Fristen nach BGB', 'Deadlines under German law'), d: L('Kündigungsfristen nach §§ 187 bis 193 BGB, mit Feiertagen je Bundesland, gestaffelten Erinnerungen und iCal-Export.', 'Notice deadlines per §§ 187–193 BGB, with state holidays, staged reminders and an iCal export.') },
    { icon: AlertTriangle, t: L('Risiken erkennen', 'Spot risks'), d: L('Regeln der Rechtsabteilung prüfen jeden Vertrag: automatische Verlängerung, unbegrenzte Haftung, fremdes Recht, fehlende AVV.', 'Rules from legal check every contract: auto-renewal, unlimited liability, foreign law, missing DPA.') },
    { icon: Stamp, t: L('Freigaben mit Vier Augen', 'Four-eyes approvals'), d: L('Mehrstufige Freigabe je nach Vertragsart und Wert, mit Vertretungen und lückenlosem Protokoll.', 'Multi-step approval by contract type and value, with deputies and a complete audit trail.') },
    { icon: MessageSquareText, t: L('Fragen an das Portfolio', 'Ask the portfolio'), d: L('„Welche Verträge verlängern sich automatisch?“ Antworten nur aus Verträgen, die Sie sehen dürfen, mit Belegstellen.', '“Which contracts renew automatically?” Answers only from contracts you may see, with cited passages.') },
    { icon: ShieldCheck, t: L('DSGVO von Anfang an', 'GDPR by design'), d: L('Mandantentrennung, Rollen, Aufbewahrungsfristen nach HGB und AO, Auskunft und Löschung, Hosting in Deutschland.', 'Tenant isolation, roles, retention per HGB and AO, access and erasure requests, hosted in Germany.') },
  ];
  return (
    <div>
      <section className="border-b border-line bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 md:py-20">
          <p className="text-sm font-semibold text-brand-700">{L('Vertragsmanagement für den Mittelstand', 'Contract management for SMEs')}</p>
          <h1 className="mt-2 max-w-3xl text-4xl font-semibold tracking-tight md:text-5xl">
            {L('Keine Kündigungsfrist mehr verpassen.', 'Never miss a notice deadline again.')}
          </h1>
          <p className="mt-4 max-w-2xl text-lg text-muted">
            {L(
              'VertragsPilot liest Verträge, schlägt Klauseln, Fristen und Risiken mit Belegstelle vor und erinnert rechtzeitig. Die Entscheidung trifft immer ein Mensch.',
              'VertragsPilot reads contracts, suggests clauses, deadlines and risks with the source passage, and reminds you in time. A person always makes the decision.',
            )}
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <LinkButton href="/login" size="lg">{L('Anmelden', 'Sign in')}</LinkButton>
            {DEMO && <LinkButton href="#demo" size="lg" variant="secondary">{L('Demo ansehen', 'View demo')}</LinkButton>}
          </div>
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-4 py-14">
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => (
            <li key={f.t}>
              <Card className="h-full p-6">
                <f.icon className="size-6 text-brand-600" aria-hidden />
                <h2 className="mt-3 font-semibold">{f.t}</h2>
                <p className="mt-1 text-sm text-muted">{f.d}</p>
              </Card>
            </li>
          ))}
        </ul>
        <p className="mt-8 rounded-lg border border-line bg-white p-4 text-sm text-muted">
          {L(
            'Hinweis: VertragsPilot ersetzt keine Rechtsberatung (§ 2 RDG). Vorschläge und Antworten sind automatisch erzeugte Hilfen, die eine fachkundige Person prüft.',
            'Note: VertragsPilot does not provide legal advice (§ 2 RDG). Suggestions and answers are automatically generated aids that a qualified person reviews.',
          )}
        </p>
      </section>
      {DEMO && (
        <section id="demo" className="mx-auto max-w-6xl scroll-mt-6 px-4 pb-8">
          <h2 className="text-2xl font-semibold tracking-tight">{L('Demo mit einem Klick', 'One-click demo')}</h2>
          <p className="mt-1 mb-5 text-muted">
            {L('Albrecht Maschinenbau GmbH aus Stuttgart: 120 erfundene Verträge, 110 Personen in 10 Abteilungen. Jede Rolle sieht etwas anderes.', 'Albrecht Maschinenbau GmbH from Stuttgart: 120 fictitious contracts, 110 people in 10 departments. Each role sees something different.')}
          </p>
          <DemoLogins />
        </section>
      )}
    </div>
  );
}
