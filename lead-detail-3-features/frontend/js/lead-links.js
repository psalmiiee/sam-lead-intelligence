/**
 * Plain links that help you CHECK a business by hand — nothing is fetched,
 * scraped or stored. They just open a normal search in a new tab, so
 * confirming "this business has no website" takes seconds instead of
 * guesswork. (A Google Maps listing often shows a Website button when the
 * business has one, which makes it a good second place to look.)
 *
 * Pure logic, no DOM access, so it can be tested in Node.
 */

function buildSearchLinks(lead) {
  const name = String(lead.company_name || "").trim();
  const place = String(lead.city || "").trim();

  const webQuery = [name, place].filter(Boolean).join(" ");
  // The address narrows Maps to the right branch when a name is common.
  const mapsQuery = [name, lead.address ? String(lead.address).trim() : place].filter(Boolean).join(" ");

  return {
    web: `https://www.google.com/search?q=${encodeURIComponent(webQuery)}`,
    maps: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(mapsQuery)}`,
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { buildSearchLinks };
}
