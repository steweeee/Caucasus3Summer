"""Внешние входные данные задаются без редактирования кода."""
import os
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
root=Path(os.environ.get('CAUCASUS_WORK',PROJECT/'work')).absolute()
old=Path(os.environ.get('CAUCASUS_ULTRA',root/'inputs/CaucasusUltra')).absolute()
seven=os.environ.get('SEVEN_ZIP','7z')
if root.resolve()!=root or root==old or root.is_relative_to(old) or old.is_relative_to(root/'Landscapes'):
    raise ValueError('Для сборки нужен отдельный обычный каталог')
