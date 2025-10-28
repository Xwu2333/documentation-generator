# Project Description
This is a document generation agent that uses the Anthropic API to automatically generate comprehensive documentation for Python projects. The system reads Python files, analyzes their structure, and creates well-organized README files following a standardized template.

## Environment Setup
1. Install required dependencies:
   ```bash
   pip install anthropic python-dotenv
   ```

2. Set up environment variables in a .env file:
   ```
   ANTHROPIC_API_KEY=your_api_key_here
   ANTHROPIC_BASE_URL=https://api.anthropic.com/v1
   ```

3. Run the agent:
   ```bash
   python src/main.py
   ```

## Architecture
- **main.py**: Main entry point that initializes the Anthropic client and runs the document generation agent
- **Tools**: Three core functions:
  - list_files: Discovers Python files in a directory
  - read_file: Reads content of files for analysis
  - write_file: Generates and saves documentation files
- **Anthropic API**: Uses Anthropic's AI model (qwen-plus-2025-09-11) to analyze code structure and generate documentation
- **Agent Loop**: Iteratively uses tools to explore codebase, analyze content, and generate documentation

## API Reference
### Tools
- `list_files(directory: str)`: Returns a JSON array of file paths relative to the project root
- `read_file(file_path: str)`: Returns the content of the specified file
- `write_file(file_path: str, content: str)`: Writes content to a file, creating directories if needed

### Anthropic Client Configuration
```python
client = anthropic.Anthropic(
    api_key=os.environ.get("ANTHROPIC_API_KEY"),
    base_url=os.getenv("ANTHROPIC_BASE_URL")
)
```

## Usage Examples
### Basic Documentation Generation
```python
# Run the agent with a target directory
run_agent("Generate documentation for the ../WeClone1020 directory. Read the Python files, analyze their structure, and create a comprehensive README_byDocumentGenerator.md in the ../WeClone1020 directory")
```

### Custom Documentation Template
```python
# Modify the prompt to customize the output structure
run_agent("Generate documentation for the ./src directory following this structure: # Project Description, ## Installation, ## Usage, ## API Reference")
```

### Manual Tool Usage
```python
# Use tools directly for debugging
files = list_files("./src")
content = read_file("./src/main.py")
write_file("./src/generated_docs.md", "# Generated Documentation\n\nThis is custom content.")
```