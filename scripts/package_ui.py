from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class StudioHook(BuildHookInterface):
    def initialize(self, version, build_data):
        if version == "editable":
            return
        dist = Path(self.root) / "frontend" / "dist"
        if not (dist / "index.html").is_file():
            raise RuntimeError(
                "Build frontend with npm run build --prefix frontend before creating the release wheel"
            )
        notices = Path(self.root) / "THIRD_PARTY_NOTICES.txt"
        generated = dist / notices.name
        if generated.read_text(encoding="utf8") != notices.read_text(encoding="utf8"):
            raise RuntimeError(
                "Review the rebuilt studio notices and refresh THIRD_PARTY_NOTICES.txt"
            )
        build_data["force_include"][str(dist)] = "feedback_garden/studio"
