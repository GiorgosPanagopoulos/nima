import { Link } from "react-router";
import Page, { Title } from "./Page";

export default function NotFound() {
  return (
    <Page>
      <Title>Δεν βρέθηκε</Title>
      <Link to="/briefings">Επιστροφή στα briefings</Link>
    </Page>
  );
}
