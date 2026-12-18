// Pages everyone has: their own account, and the wait for approval.

import { get, post } from "./api.js";
import { field, form, h, panel, say } from "./ui.js";
import { hero } from "./welcome.js";

const ROLES = { participant: "Participant", researcher: "Researcher", admin: "Admin" };

export async function account({ user, refresh }) {
  const facts = [["Name", user.name], ["Email", user.email], ["Role", ROLES[user.role]], ["Works at", user.organisation], ["Research ID", user.participant_id]];
  let identity = null;
  if (user.role === "researcher" && user.status === "ACTIVE") {
    try { identity = await get("/identity/me"); } catch { identity = { canonical_id: "", providers: [] }; }
  }
  return [
    h("h1", { class: "over" }, "My account"),
    h("div", { class: "halves" },
      panel("light", { glow: "left" }, h("h2", {}, "About you"),
        h("dl", {}, facts.filter(([, value]) => value).map(([name, value]) => h("div", {}, h("dt", {}, name), h("dd", {}, value)))),
        user.participant_id && h("p", { class: "quiet" }, "Researchers only ever see your research ID, never your name or email."),
        identity && h("div", {},
          h("h3", {}, "Linked logins"),
          h("p", { class: "quiet" }, "ORCID, Google, or your institution share one question budget. A second account does not get a fresh allowance."),
          identity.providers.length
            ? h("ul", {}, identity.providers.map((row) => h("li", {}, `${row.provider}: ${row.provider_subject}`)))
            : h("p", {}, "None linked yet."),
          form([
            field("Provider", "provider", { as: "select", options: [["orcid", "ORCID"], ["google", "Google"], ["institution", "Institution"]] }),
            field("Account at that provider", "provider_subject", { maxlength: 200, hint: "A mock identifier, for example acct:orcid.org/0000-0002-xxxx." }),
          ], "Link this login", async (values) => {
            const { token } = await post("/identity/challenge", { provider: values.provider });
            await post("/identity/link", { ...values, token });
            say("That login now shares your question budget.");
            await refresh();
          }, { kind: "soft" }))),
      panel("light", { glow: "right" }, h("h2", {}, "Change your password"), form([
        field("Current password", "current", { type: "password", autocomplete: "current-password" }),
        field("New password", "new", { type: "password", minlength: 10, autocomplete: "new-password", hint: "At least 10 characters. Your other browsers will be signed out." }),
      ], "Save password", async (values, node) => { await post("/auth/password", values); node.reset(); say("Your new password is saved."); }))),
  ];
}

export function waiting({ user }) {
  return hero({
    title: "You're on the list", small: false,
    text: [`An admin will check that you work at ${user.organisation}, then switch your account on.`,
      "After that you can propose a research project and start asking questions. There's nothing else you need to do for now."],
  });
}
