import os
import shutil
import glob
import subprocess

# Define paths
base_path = os.getcwd()
modules = ['shared_kernel', 'ai_answer_module', 'ai_search_module', 'rag_agent']
sources_folders = {
    'ai_answer_module': 'sources',
    'ai_search_module': 'sources',
    'rag_agent': 'sources'
}

def delete_dist_and_sources():
    for module in modules:
        module_path = os.path.join(base_path, module)

        # Delete dist
        dist_path = os.path.join(module_path, 'dist')
        if os.path.exists(dist_path):
            shutil.rmtree(dist_path)
            print(f"✅ Deleted dist in {module}")
        else:
            print(f"⚠️ dist not found in {module}, skipping...")

        # Delete sources/*
        if module in sources_folders:
            sources_path = os.path.join(module_path, sources_folders[module])
            if os.path.exists(sources_path):
                shutil.rmtree(sources_path)
                print(f"✅ Cleared sources in {module}")
            else:
                print(f"⚠️ sources folder not found in {module}, skipping...")

def build_module(module):
    try:
        subprocess.run(['uv', 'build'], cwd=os.path.join(base_path, module), check=True)
        print(f"🔨 Built {module}")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to build {module}: {e}")

def find_whl(module):
    dist_path = os.path.join(base_path, module, 'dist')
    files = glob.glob(os.path.join(dist_path, '*.whl'))
    if not files:
        print(f"⚠️ No .whl file found in {module}")
        return None
    return files[0]

def install_whl_into_rag_agent(whl_path, package_name):
    if not whl_path:
        print(f"⚠️ No wheel provided for {package_name}, skipping...")
        return

    rag_agent_sources = os.path.join(base_path, 'rag_agent', 'sources')

    # Ensure sources folder is present
    os.makedirs(rag_agent_sources, exist_ok=True)

    # Copy .whl into rag_agent/sources/
    whl_filename = os.path.basename(whl_path)
    target_path = os.path.join(rag_agent_sources, whl_filename)
    shutil.copy(whl_path, target_path)
    print(f"📂 Copied {whl_filename} to rag_agent/sources/")

    # Remove old package if exists
    try:
        subprocess.run(['uv', 'remove', package_name],
                       cwd=os.path.join(base_path, 'rag_agent'),
                       check=True)
        print(f"🧹 Removed existing {package_name} from rag_agent")
    except subprocess.CalledProcessError:
        print(f"⚠️ Package {package_name} was not previously installed in rag_agent, skipping remove...")

    # Install new .whl package
    try:
        subprocess.run(['uv', 'add', os.path.join('sources', whl_filename)],
                       cwd=os.path.join(base_path, 'rag_agent'),
                       check=True)
        print(f"📦 Installed {package_name} in rag_agent")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install {package_name} in rag_agent, but continuing. Reason: {e}")

def full_automation():
    delete_dist_and_sources()

    # Build shared_kernel
    build_module('shared_kernel')
    whl_shared = find_whl('shared_kernel')

    # Install shared_kernel into ai_answer and build
    install_whl_into_rag_agent(whl_shared, 'shared-kernel')
    install_whl_into_module('ai_answer_module', whl_shared)
    build_module('ai_answer_module')
    whl_answer = find_whl('ai_answer_module')

    # Install shared_kernel into ai_search and build
    install_whl_into_module('ai_search_module', whl_shared)
    build_module('ai_search_module')
    whl_search = find_whl('ai_search_module')

    # Install ai_answer into rag_agent
    install_whl_into_rag_agent(whl_answer, 'ai-answer')

    # Install ai_search into rag_agent
    install_whl_into_rag_agent(whl_search, 'ai-search')

    print("\n🎉 Automation Complete!")

def install_whl_into_module(module, whl_path):
    if not whl_path:
        return

    sources_dir = os.path.join(base_path, module, 'sources')

    if os.path.exists(sources_dir):
        shutil.rmtree(sources_dir)
    os.makedirs(sources_dir)

    whl_name = os.path.basename(whl_path)
    target_path = os.path.join(sources_dir, whl_name)

    shutil.copy(whl_path, target_path)
    print(f"📂 Copied {whl_name} to {module}/sources/")

    try:
        subprocess.run(['uv', 'remove', whl_name.split('-')[0]],
                       cwd=os.path.join(base_path, module),
                       check=True)
        print(f"🧹 Removed old {whl_name.split('-')[0]} from {module}")
    except subprocess.CalledProcessError:
        print(f"⚠️ {whl_name.split('-')[0]} not previously installed in {module}")

    try:
        subprocess.run(['uv', 'add', os.path.join('sources', whl_name)],
                       cwd=os.path.join(base_path, module),
                       check=True)
        print(f"📦 Installed {whl_name.split('-')[0]} in {module}")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install {whl_name.split('-')[0]} in {module}. Reason: {e}")

if __name__ == "__main__":
    print("🚀 Starting first automation run...")
    full_automation()
    
    print("\n" + "="*50)
    print("🔄 Starting second automation run...")
    full_automation()
    
    print("\n🎯 Both automation runs completed successfully!")
