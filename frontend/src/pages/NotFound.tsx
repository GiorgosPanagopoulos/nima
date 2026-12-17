import { Link } from "react-router";
import Logo from "../components/Logo";
import Page, { Title } from "./Page";

export default function NotFound({ message }: { message?: string }) {
  return (
    <Page>
      <Logo variant="full" className="my-8" />
      <Title>Δεν βρέθηκε</Title>
      {message && <p className="m-0 text-ink-soft">{message}</p>}
      <Link to="/briefings">Επιστροφή στα briefings</Link>
    </Page>
  );
}
