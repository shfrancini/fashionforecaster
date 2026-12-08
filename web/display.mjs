// AI-assisted implementation; see ATTRIBUTION.md.
export function displayText(value = "") {
  return String(value)
    .replaceAll("GeoStyle Barcelona Flickr", "International photo sample")
    .replaceAll("StreetStyle-27K US city sample", "US photo sample")
    .replace(/Barcelona reference/gi, "International photo sample")
    .replace(/Barcelona/gi, "International sample")
    .replaceAll("—", "–");
}
export function displayData(raw) {
  const definitions = raw.audit.definitions.map((d) => ({
    ...d,
    location: displayText(d.location),
  }));
  return {
    ...raw,
    audit: { ...raw.audit, definitions },
    cohorts: Object.fromEntries(
      Object.entries(raw.cohorts).map(([id, c]) => [
        id,
        {
          ...c,
          audit: { ...c.audit, collection: displayText(c.audit.collection) },
        },
      ]),
    ),
  };
}
