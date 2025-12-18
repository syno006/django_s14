from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from .agent_config import AGENT_CARD
import json
import time
import requests
from django.shortcuts import render
import os
import json
import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from dotenv import load_dotenv
import google.generativeai as genai
from .agent_config import AGENT_CARD
# 1. Chargement des variables d'environnement
load_dotenv()

# 2. Vérification de la clé API
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    print("⚠️ ATTENTION : La clé GEMINI_API_KEY est manquante dans le fichier .env")

# 3. Configuration Gemini
genai.configure(api_key=api_key)

# 4. Initialisation du modèle
model = genai.GenerativeModel("gemini-2.5-flash")


@require_http_methods(["GET"])
def get_agent_card(request):
    """
    Endpoint de Découverte :
    Permet aux autres agents de lire notre Agent Card.
    """
    return JsonResponse(AGENT_CARD)


@csrf_exempt
@require_http_methods(["POST"])
def handle_task(request):
    """
    Endpoint de Tâche :
    Reçoit un message A2A, appelle Gemini, et renvoie le résumé.
    """
    try:
        # --- A. Lecture et validation ---
        data = json.loads(request.body)

        payload = data.get("payload", {})
        content_to_process = payload.get("content")

        task_id = data.get("task_id")
        sender_id = data.get("sender_agent_id")

        if not content_to_process:
            return JsonResponse(
                {"error": "Le champ 'content' est manquant dans le payload"},
                status=400
            )

        print(
            f"🤖 Traitement Gemini pour la tâche {task_id} "
            f"(Reçue de {sender_id})..."
        )

        # --- B. Intelligence : Appel Gemini ---
        try:
            prompt = (
                "Tu es un expert en synthèse. "
                "Résume ce texte en français de manière concise :\n\n"
                f"{content_to_process}"
            )

            response_ai = model.generate_content(prompt)
            summary = response_ai.text

        except Exception as e:
            # Erreurs Gemini : quota, internet, clé invalide…
            return JsonResponse(
                {"error": f"Erreur Gemini : {str(e)}"},
                status=500
            )

        # --- C. Construction de la réponse A2A ---
        response_data = {
            "task_id": task_id,
            "status": "completed",
            "result": summary,
            "metadata": {
                "processor": "Gemini-2.5-Flash",
                "agent_version": AGENT_CARD["version"],
                "original_length": len(content_to_process)
            }
        }

        return JsonResponse(response_data)

    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    except Exception as e:
        return JsonResponse(
            {"error": f"Erreur serveur : {str(e)}"},
            status=500
        )

@require_http_methods(["GET", "POST"])
def interface_client(request):
    """
    Interface Web jouant le rôle d'un Client A2A.
    Elle communique avec l'agent uniquement via HTTP.
    """
    summary = None
    original_text = ""

    if request.method == "POST":
        original_text = request.POST.get("text_input")

        # Message A2A envoyé à l'agent
        a2a_message = {
            "task_id": "web-req-001",
            "sender_agent_id": "web-interface-client",
            "payload": {
                "content": original_text
            }
        }

        # Appel HTTP réel vers l'agent
        api_url = "http://127.0.0.1:8000/api/agent/tasks/"

        try:
            response = requests.post(api_url, json=a2a_message)

            if response.status_code == 200:
                summary = response.json().get('result')
            else:
                summary = "Erreur de l'agent : " + response.text

        except Exception as e:
            summary = f"Erreur de connexion : {str(e)}"

    return render(
        request,
        "interface.html",
        {
            "summary": summary,
            "original_text": original_text
        }
    )

