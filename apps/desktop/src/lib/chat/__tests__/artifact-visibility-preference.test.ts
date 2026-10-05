import {
  ARTIFACT_VISIBILITY_STORAGE_KEY,
  readPersistedArtifactVisibility,
  writePersistedArtifactVisibility,
} from "@/lib/chat/artifact-visibility-preference";

describe("artifact-visibility-preference", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  test("returns empty record when storage is empty", () => {
    expect(readPersistedArtifactVisibility()).toEqual({});
  });

  test("returns empty record when storage contains invalid JSON", () => {
    window.localStorage.setItem(
      ARTIFACT_VISIBILITY_STORAGE_KEY,
      "invalid-json{",
    );
    expect(readPersistedArtifactVisibility()).toEqual({});
  });

  test("filters out non-boolean or invalid entries", () => {
    window.localStorage.setItem(
      ARTIFACT_VISIBILITY_STORAGE_KEY,
      JSON.stringify({
        "thread-1": true,
        "thread-2": false,
        "thread-invalid": "yes",
        "": true,
      }),
    );
    expect(readPersistedArtifactVisibility()).toEqual({
      "thread-1": true,
      "thread-2": false,
    });
  });

  test("writes preferences to localStorage", () => {
    writePersistedArtifactVisibility({
      "thread-1": true,
      "thread-2": false,
    });

    expect(
      JSON.parse(
        window.localStorage.getItem(ARTIFACT_VISIBILITY_STORAGE_KEY) ?? "{}",
      ),
    ).toEqual({
      "thread-1": true,
      "thread-2": false,
    });
  });

  test("removes item from storage when empty object is passed", () => {
    window.localStorage.setItem(
      ARTIFACT_VISIBILITY_STORAGE_KEY,
      JSON.stringify({ "thread-1": true }),
    );

    writePersistedArtifactVisibility({});
    expect(
      window.localStorage.getItem(ARTIFACT_VISIBILITY_STORAGE_KEY),
    ).toBeNull();
  });
});
