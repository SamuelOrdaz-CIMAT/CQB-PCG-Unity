from __future__ import annotations

import sys
from pathlib import Path

from flask import Flask, jsonify, request, send_file


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if __package__:
    from . import service
else:
    import service


def create_app() -> Flask:
    app = Flask(__name__)

    @app.after_request
    def add_cors_headers(response):
        response.headers.setdefault("Access-Control-Allow-Origin", "*")
        response.headers.setdefault("Access-Control-Allow-Headers", "Content-Type")
        response.headers.setdefault("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        return response

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({
            "ok": True,
            "evaluation_contract_version": service.EVALUATION_CONTRACT_VERSION,
            "service": "cqb-layout-api",
            "engine": service.RUNTIME_ALGORITHM,
            "default_algorithm": service.RUNTIME_ALGORITHM,
            "algorithms": list(service.SUPPORTED_ALGORITHMS),
            "aliases": {k: v for k, v in service.ALGO_ALIASES.items() if k},
        })

    @app.route("/layout-spec/parse", methods=["POST"])
    def parse_layout_spec():
        payload = request.get_json(silent=True) or {}
        instruction = str(payload.get("instruction", "")).strip()

        spec, report = service.parse_layout_instruction(
            instruction,
            service.LayoutSpec.from_config(),
        )
        return jsonify({
            "ok": True,
            "spec": spec.to_dict(),
            "parse_report": report,
        })

    @app.route("/generate", methods=["GET"])
    def generate_map():
        try:
            seed_param = request.args.get("seed", default=None, type=int)
            algo_param = request.args.get("algo", default=service.RUNTIME_ALGORITHM, type=str)
            strict_param = service.bool_value(request.args.get("strict", default=False))
            max_retries_raw = request.args.get("max_retries", default=None, type=int)
            min_score_param = request.args.get("min_score", default=0.40, type=float)
            instruction_param = request.args.get("instruction", default="", type=str)
            map_size_param = request.args.get("map_size", default=None, type=float)
            include_image_param = service.bool_value(request.args.get("include_image", default=False))
            image_mode_param = request.args.get("image_mode", default="path", type=str).lower()
            scenario_param = request.args.get("scenario", default="", type=str)
            target_funnels_param = request.args.get("target_funnels", default=None, type=int)
            funnel_kind_param = request.args.get("funnel_kind", default="", type=str)
            difficulty_param = request.args.get("difficulty", default="", type=str)

            spec = service.LayoutSpec.from_config()
            parse_report = None
            if instruction_param.strip():
                spec, parse_report = service.parse_layout_instruction(instruction_param, spec)
            applied_map_size = service.apply_map_size(spec, map_size_param)
            generation_control = service.build_generation_control(
                instruction=instruction_param,
                scenario=scenario_param,
                target_funnels=target_funnels_param,
                funnel_kind=funnel_kind_param,
                difficulty=difficulty_param,
            )

            max_retries_param = max_retries_raw
            if max_retries_param is None:
                max_retries_param = 50 if (strict_param or generation_control.get("enabled")) else 1

            plan_data = service.generate_cqb_plan(
                seed=seed_param,
                algo=algo_param,
                strict=strict_param,
                max_retries=max_retries_param,
                min_score=min_score_param,
                spec=spec,
                include_image=include_image_param,
                image_mode=image_mode_param,
                generation_control=generation_control,
            )

            if parse_report is not None:
                plan_data["meta"]["instruction"] = instruction_param
                plan_data["meta"]["parse_report"] = parse_report
            if applied_map_size is not None:
                plan_data["meta"]["explicit_map_size"] = applied_map_size

            status = 422 if not plan_data.get("ok", False) else 200
            return jsonify(plan_data), status
        except service.UnsupportedAlgorithmError as ex:
            return jsonify({"ok": False, "error": str(ex)}), 400
        except Exception as ex:
            return jsonify({"ok": False, "error": str(ex)}), 500

    @app.route("/pipeline/run", methods=["POST"])
    def run_pipeline_command():
        payload = request.get_json(silent=True) or {}
        command = str(payload.get("command", "generate_batch")).strip().lower()

        if command not in ("generate_batch", "run_main"):
            return jsonify({
                "ok": False,
                "error": "Unsupported command. Use 'generate_batch' or 'run_main'.",
            }), 400

        base_seed = payload.get("base_seed", None)
        if base_seed is not None:
            try:
                base_seed = int(base_seed)
            except (TypeError, ValueError):
                base_seed = None

        try:
            result = service.run_batch_pipeline(
                algo=str(payload.get("algo", service.RUNTIME_ALGORITHM)),
                count=int(payload.get("count", 5)),
                base_seed=base_seed,
                strict=service.bool_value(payload.get("strict", False)),
                max_retries=int(payload.get("max_retries", 50)),
                min_score=float(payload.get("min_score", 0.40)),
                instruction=str(payload.get("instruction", "")),
                map_size=payload.get("map_size", None),
                scenario=str(payload.get("scenario", "")),
                target_funnels=payload.get("target_funnels", None),
                funnel_kind=str(payload.get("funnel_kind", "")),
                difficulty=str(payload.get("difficulty", "")),
                command=command,
            )
            return jsonify(result)
        except service.UnsupportedAlgorithmError as ex:
            return jsonify({"ok": False, "error": str(ex)}), 400
        except Exception as ex:
            return jsonify({"ok": False, "error": str(ex)}), 500

    @app.route("/maps", methods=["GET"])
    def list_saved_maps():
        try:
            algo_param = request.args.get("algo", default="all", type=str)
            limit_param = request.args.get("limit", default=200, type=int)
            return jsonify(service.list_saved_maps(algo_param, limit_param))
        except service.UnsupportedAlgorithmError as ex:
            return jsonify({"ok": False, "error": str(ex)}), 400
        except Exception as ex:
            return jsonify({"ok": False, "error": str(ex)}), 500

    @app.route("/maps/load", methods=["GET"])
    def load_saved_map():
        path_param = request.args.get("path", default="", type=str).strip()
        map_id_param = request.args.get("map_id", default="", type=str).strip()
        include_image_param = service.bool_value(request.args.get("include_image", default=False))
        image_mode_param = request.args.get("image_mode", default="path", type=str).lower()

        data, status = service.load_saved_map(
            path=path_param,
            map_id=map_id_param,
            include_image=include_image_param,
            image_mode=image_mode_param,
        )
        return jsonify(data), status

    @app.route("/output/<path:filename>", methods=["GET"])
    def serve_output_file(filename):
        abs_path = service.resolve_output_file(filename)
        if abs_path is None:
            return jsonify({"ok": False, "error": "Output file not found."}), 404
        return send_file(abs_path)

    return app


app = create_app()


if __name__ == "__main__":
    print("Iniciando Servidor Generador CQB Integrado en http://localhost:5000...")
    print("Motor unico:      Shape Grammar")
    print("Generate:         http://localhost:5000/generate")
    print("Strict:           http://localhost:5000/generate?strict=true&min_score=0.40&max_retries=80")
    print("Escenario novato: http://localhost:5000/generate?map_size=20&scenario=fatal_funnel&target_funnels=1&difficulty=novice&funnel_kind=cross&max_retries=120")
    print("Imagen path:      http://localhost:5000/generate?include_image=true&image_mode=path")
    print("Imagen base64:    http://localhost:5000/generate?include_image=true&image_mode=base64")
    print("Parse Spec POST:  http://localhost:5000/layout-spec/parse")
    print("Pipeline POST:    http://localhost:5000/pipeline/run")
    print("List maps:        http://localhost:5000/maps?algo=shape_grammar")
    print("Load map:         http://localhost:5000/maps/load?path=output/shape_grammar/json/plano_tactico_01.json")
    app.run(host="0.0.0.0", port=5000, debug=True)
