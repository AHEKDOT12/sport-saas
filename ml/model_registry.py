import json
import pickle
from pathlib import Path

from django.conf import settings
from django.utils import timezone


MODEL_DIR_SETTING = 'ACTIVITY_MODEL_DIR'
MODEL_DIR_NAME = 'activity_models'
MODEL_FILENAME = 'model.pkl'
METADATA_FILENAME = 'metadata.json'


def get_model_root(model_dir=None):
    if model_dir is not None:
        return Path(model_dir)

    configured = getattr(settings, MODEL_DIR_SETTING, None)

    if configured:
        return Path(configured)

    return settings.BASE_DIR / MODEL_DIR_NAME


def build_version():
    return timezone.now().strftime('activity-ml-v%Y%m%d%H%M%S')


def get_model_path(version, model_dir=None):
    return get_model_root(model_dir) / version


def save_model(model, metadata, model_dir=None):
    version = metadata['version']
    path = get_model_path(version, model_dir)
    path.mkdir(parents=True, exist_ok=True)

    with open(path / MODEL_FILENAME, 'wb') as file:
        pickle.dump(model, file)

    with open(path / METADATA_FILENAME, 'w', encoding='utf-8') as file:
        json.dump(metadata, file, indent=2, ensure_ascii=False)

    return path


def load_model(version=None, model_dir=None):
    path = get_model_root(model_dir)

    if version is None:
        version = get_latest_version(model_dir=model_dir)

    if version is None:
        return None

    model_path = path / version

    with open(model_path / MODEL_FILENAME, 'rb') as file:
        model = pickle.load(file)

    with open(model_path / METADATA_FILENAME, encoding='utf-8') as file:
        metadata = json.load(file)

    return {
        'model': model,
        'metadata': metadata,
        'path': model_path,
    }


def get_latest_version(model_dir=None):
    root = get_model_root(model_dir)

    if not root.exists():
        return None

    versions = [
        item.name
        for item in root.iterdir()
        if item.is_dir() and (item / METADATA_FILENAME).exists()
    ]

    if not versions:
        return None

    return sorted(versions)[-1]
