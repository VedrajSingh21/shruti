import suite from "../../../datasets/pilot.json";

function expectedLabel(c) {
  if (c.review_status?.startsWith("HOLD")) return "Held pending synthetic replacement";
  const e = c.expected;
  switch (c.entity_type) {
    case "currency": return `INR ${e.amount} (${e.target_role})`;
    case "date": return `${e.date} (${e.target_role})`;
    case "time": return `${e.time_24h} (${e.target_role})`;
    case "identifier": return `${e.characters} (${e.target_role} — preserve leading zeros)`;
    case "measurement": return `${e.value} ${e.unit} (${e.target_role})`;
    case "acronym_and_currency": return `${e.acronym} + INR ${e.amount}`;
    default: return "Unresolved target";
  }
}

export function mapPilotCases(cases) {
  return cases.map((c) => {
  const held = c.review_status?.startsWith("HOLD") || c.id === "P06";
  return {
    id: c.id,
    entity_type: c.entity_type,
    held,
    expected: expectedLabel(c),
    baseline: held ? "Held pending independent synthetic replacement." : c.baseline,
    variants: held ? {} : c.variants,
  };
});
}

export const PILOT_CASES = mapPilotCases(suite.cases);
