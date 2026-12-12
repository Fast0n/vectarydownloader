import json
import os
import re
import shutil
import subprocess

import requests

BASE_URL = "https://app.vectary.com/viewer/data/{model_id}/gltf/{path}"


def download_file(url, file_name):
    try:
        # Make GET request
        # URI con sottocartelle (es. textures/a.png): crea le cartelle
        folder = os.path.dirname(file_name)
        if folder:
            os.makedirs(folder, exist_ok=True)

        response = requests.get(url, stream=True, timeout=60)
        response.raise_for_status()  # Check for HTTP errors

        # Save the content to a file
        with open(file_name, "wb") as file:
            for chunk in response.iter_content(chunk_size=8192):
                file.write(chunk)

        return file_name
    except requests.exceptions.RequestException as e:
        print(f"Error while downloading {file_name}: {e}")
        return None


def extract_uris(data):
    """Recursive function to extract 'uri' values from a JSON object."""
    uris = []
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "uri":
                uris.append(value)
            else:
                uris.extend(extract_uris(value))
    elif isinstance(data, list):
        for item in data:
            uris.extend(extract_uris(item))
    return uris


def main():
    if shutil.which("gltf-pipeline") is None:
        print("gltf-pipeline not found: install it with 'npm install -g gltf-pipeline'")
        return

    input_user = input("Enter Vectary URL: ")
    pattern = r"(?<=model=)[a-f0-9\-]+"

    match = re.search(pattern, input_user)
    if match:
        model_id = match.group(0)
        print("ID found:", model_id)

        # Download the .gltf model
        file_name = download_file(BASE_URL.format(model_id=model_id, path=f"{model_id}.gltf"), f"{model_id}.gltf")
        if not file_name:
            return

        # Load the JSON file
        with open(file_name, "r", encoding="utf-8") as file:
            data = json.load(file)

        # Extract all "uri" values; data: URIs are already embedded in the file
        all_uris = [uri for uri in dict.fromkeys(extract_uris(data))
                    if not uri.startswith("data:") and ".." not in uri.split("/")]
        print(f"Downloading {len(all_uris)} files...")

        downloaded = []
        for uri in all_uris:
            if download_file(BASE_URL.format(model_id=model_id, path=uri), uri):
                downloaded.append(uri)

        try:
            # gltf -> glb (embeds all resources) -> self-contained gltf
            subprocess.run(["gltf-pipeline", "-i", file_name, "-o", f"{model_id}.glb"], check=True)
            subprocess.run(["gltf-pipeline", "-i", f"{model_id}.glb", "-o", file_name], check=True)
        except subprocess.CalledProcessError as e:
            print(f"Conversion failed: {e}. Downloaded files have been kept.")
            return

        # Clean up the temporary files
        for uri in downloaded:
            os.remove(uri)
        os.remove(f"{model_id}.glb")
        print(f"Done: {file_name}")


    else:
        print("No ID found.")


if __name__ == "__main__":
    main()
