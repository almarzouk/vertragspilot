import type { Metadata } from 'next';
import { getLocale } from 'next-intl/server';
import { FictionNote, Prose } from '@/components/prose';

export const metadata: Metadata = { title: 'Impressum' };

export default async function Impressum() {
  const de = (await getLocale()) === 'de';
  const f = de ? 'fiktiv' : 'fictitious';
  return (
    <Prose title={de ? 'Impressum' : 'Legal notice'}>
      <FictionNote de={de} />
      <h2>{de ? 'Angaben gemäß § 5 DDG' : 'Information according to § 5 DDG'}</h2>
      <p>
        VertragsPilot Software GmbH ({f})
        <br />
        Musterstraße 1
        <br />
        70173 Stuttgart
      </p>
      <p>
        {de ? 'Vertreten durch die Geschäftsführung' : 'Represented by the management'}: Martin Beispiel ({f})
        <br />
        {de ? 'Registergericht' : 'Register court'}: Amtsgericht Stuttgart, HRB 000000 ({f})
      </p>
      <h2>{de ? 'Kontakt' : 'Contact'}</h2>
      <p>E-Mail: kontakt@vertragspilot.example</p>
      <h2>{de ? 'Verantwortlich für das Portfolio-Projekt' : 'Responsible for the portfolio project'}</h2>
      <p>
        {de
          ? 'Portfolio-Projekt zur Softwareentwicklung. Der Quellcode ist öffentlich auf GitHub einsehbar; Kontaktangaben stehen im dortigen Profil.'
          : 'Software development portfolio project. The source code is public on GitHub; contact details are in the profile there.'}
      </p>
      <h2>{de ? 'Keine Rechtsberatung' : 'No legal advice'}</h2>
      <p>
        {de
          ? 'VertragsPilot erbringt keine Rechtsdienstleistung im Sinne von § 2 RDG. Vorschläge, Risikohinweise und Antworten werden automatisch aus dem Vertragstext erzeugt und von fachkundigen Personen geprüft und entschieden.'
          : 'VertragsPilot does not provide legal services within the meaning of § 2 RDG. Suggestions, risk notes and answers are generated automatically from the contract text and are reviewed and decided by qualified people.'}
      </p>
      <h2>{de ? 'Haftung für Inhalte' : 'Liability for content'}</h2>
      <p>
        {de
          ? 'Diese Demo dient ausschließlich der Vorführung. Es werden keine echten Verträge verwaltet und keine E-Mails versendet. Die Daten werden jede Nacht um 05:10 Uhr zurückgesetzt.'
          : 'This demo is for demonstration only. No real contracts are managed and no emails are sent. The data is reset every night at 05:10 Berlin time.'}
      </p>
    </Prose>
  );
}
