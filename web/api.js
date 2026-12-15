// 화면과 무관한 API 호출부. Expo로 옮길 때 이 파일은 base 주소만 바꿔 그대로 쓴다.
// 실패하면 Error.code에 오류 코드가 담긴다(locales의 err.<code>).
export function createApi(base = "") {
  async function call(path, body) {
    let res;
    try {
      res = await fetch(`${base}/api/v1${path}`, body === undefined ? undefined : {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
    } catch {
      throw Object.assign(new Error("network"), { code: "network" });
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const code = typeof data.detail === "string" ? data.detail : "generic";
      throw Object.assign(new Error(code), { code });
    }
    return data;
  }
  return {
    content: (lang) => call(`/content?lang=${encodeURIComponent(lang)}`),
    geocode: (query, lang) => call("/geocode", { query, lang }),
    recommend: (place, body) => call(`/recommendations/${place === "home" ? "home" : "restaurants"}`, body),
    more: (sessionId) => call(`/recommendations/${encodeURIComponent(sessionId)}/next`, {}),
    mood: (body) => call("/mood", body),
    moodPlaces: (body) => call("/mood/places", body),
  };
}
