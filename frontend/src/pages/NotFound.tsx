import { Link } from "react-router";
import Logo from "../components/Logo";
import Page, { Title } from "./Page";

export default function NotFound() {
  return (
    <Page>
      <Logo variant="full" className="my-8" />
      <Title>Δεν βρέθηκε</Title>
      <Link to="/briefings">Επιστροφή στα briefings</Link>
    </Page>
  );
}
