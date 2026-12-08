import os


def write_atomic(disk, name, temporary, content):
    with disk.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY) as descriptor:
        disk.write(descriptor, content, 0)
        disk.sync(descriptor)
    disk.replace(temporary, name)
    disk.sync_directory()
