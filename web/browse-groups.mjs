// AI-assisted implementation; see ATTRIBUTION.md.
export function browseGroups(definitions) {
  return [
    { id: "search", label: "Google search interest", measurement: "search" },
    { id: "outfit", label: "Clothing in photographs", measurement: "outfit" },
  ]
    .map((group) => ({
      ...group,
      definitions: definitions.filter(
        (d) => d.measurement === group.measurement,
      ),
    }))
    .filter((group) => group.definitions.length);
}
