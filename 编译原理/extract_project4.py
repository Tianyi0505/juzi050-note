"""安全解压项目四课程资料，拒绝路径穿越和无关 macOS 临时文件。"""
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parent
archive = root / '项目4-综合实验-v2.5.zip'
destination = root / '项目4-综合实验-v2.5'
with ZipFile(archive) as z:
    for entry in z.infolist():
        name = Path(entry.filename)
        if name.is_absolute() or '..' in name.parts:
            raise ValueError(f'不安全路径: {entry.filename}')
        if entry.is_dir() or name.name.startswith('.~') or name.name == '.DS_Store':
            continue
        # ZIP 自带项目顶层目录，解压后保留一层即可。
        target = root / name
        if not target.resolve().is_relative_to(destination.resolve()):
            raise ValueError(f'越界路径: {entry.filename}')
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(z.read(entry))
        elif target.read_bytes() != z.read(entry):
            raise FileExistsError(f'已存在不同文件: {target}')
        print(target.relative_to(root))
