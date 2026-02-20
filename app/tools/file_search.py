import os, fnmatch

def file_search(pattern: str, directory: str = "/tmp") -> dict:
    try:
        matches = []
        for root, dirs, files in os.walk(directory):
            for f in fnmatch.filter(files, pattern):
                matches.append(os.path.join(root, f))
        return {"matches": matches, "count": len(matches)}
    except Exception as e:
        return {"error": str(e)}
