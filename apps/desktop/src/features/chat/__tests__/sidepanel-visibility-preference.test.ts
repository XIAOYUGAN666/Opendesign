import {
  SIDEPANEL_VISIBILITY_STORAGE_KEY,
  readPersistedSidePanelVisibility,
  writePersistedSidePanelVisibility,
} from "@/features/chat/sidepanel-visibility-preference";

describe("sidepanel-visibility-preference", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  test("returns empty record when storage is empty", () => {
    expect(readPersistedSidePanelVisibility()).toEqual({});
  });

  test("returns empty record when storage contains invalid JSON", () => {
    window.localStorage.setItem(
      SIDEPANEL_VISIBILITY_STORAGE_KEY,
      "invalid-json{",
    );
    expect(readPersistedSidePanelVisibility()).toEqual({});
  });

  test("filters out non-boolean or invalid entries", () => {
    window.localStorage.setItem(
      SIDEPANEL_VISIBILITY_STORAGE_KEY,
      JSON.stringify({
        "thread-1": true,
        "thread-2": false,
        "thread-invalid": "yes",
        "": true,
      }),
    );
    expect(readPersistedSidePanelVisibility()).toEqual({
      "thread-1": true,
      "thread-2": false,
    });
  });

  test("writes preferences to localStorage", () => {
    writePersistedSidePanelVisibility({
      "thread-1": true,
      "thread-2": false,
    });

    expect(
      JSON.parse(
        window.localStorage.getItem(SIDEPANEL_VISIBILITY_STORAGE_KEY) ?? "{}",
      ),
    ).toEqual({
      "thread-1": true,
      "thread-2": false,
    });
  });

  test("removes item from storage when empty object is passed", () => {
    window.localStorage.setItem(
      SIDEPANEL_VISIBILITY_STORAGE_KEY,
      JSON.stringify({ "thread-1": true }),
    );

    writePersistedSidePanelVisibility({});
    expect(
      window.localStorage.getItem(SIDEPANEL_VISIBILITY_STORAGE_KEY),
    ).toBeNull();
  });
});
