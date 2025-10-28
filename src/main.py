from email import message
import anthropic
import os
import json
import logging
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime


def setup_logger():
    """
    Setup logging with both file and console handlers.
    Creates a timestamped log file in the logs/ directory.
    
    Returns:
        logging.Logger: Configured logger instance
    """
    # Setup logging
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"doc_generator_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    # Create logger
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)

    # Create formatters
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    # File handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # Add handlers to logger
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info(f"Logging to file: {log_file}")
    
    return logger


tools = [
    {
        "name": "list_files",
        "description": "List all files in a directory. Returns file paths relative to the project root. Use this to discover what files exist before reading them.",
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "The directory path to list files from",
                }
            },
            "required": ["directory"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file from the filesystem. Use this after listing files to examine their contents.",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "The path to the file to read",
                }
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file. Use this to save generated documentation. Creates the file if it does not exist, overwrites if it does.",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "The path where the file should be written",
                },
                "content": {
                    "type": "string",
                    "description": "The content to write to the file",
                }
            },
            "required": ["file_path", "content"],
        },
    },
]

def execute_tool(tool_name: str, tool_input: dict, logger: logging.Logger) -> str:
    if tool_name == "list_files":
        try:
            dir_path = Path(tool_input["directory"]).resolve()
            logger.info(f"Directory absolute path: {dir_path}")
            # print("Directory absolute path: ", dir_path)
            files = []

            for file_path in dir_path.rglob("*"):
                if any(part.startswith('.') for part in file_path.parts[1:]):  # [1:] skips '.'
                    continue
                if file_path.is_file():
                    logger.info(f"File path: {file_path}")
                    # print("File path: ", file_path)
                    # Filter for relevant files
                    if file_path.suffix in ['.py', '.js', '.ts', '.tsx', '.jsx']:
                        # Skip test files
                        if 'test' in file_path.name or 'spec' in file_path.name:
                            continue
                        # Skip config files
                        # if 'config' in file_path.name:
                        #     continue

                        # relative_path = file_path.relative_to(Path.cwd())
                        relative_path = file_path.relative_to(dir_path)
                        logger.info(f"Relative path: {relative_path}")
                        # print("Relative path: ", relative_path)
                        files.append(str(relative_path))
            logger.info(f"All listed files: {json.dumps(files, indent=2)}")
            # print("All listed files: ", json.dumps(files, indent=2))
            return json.dumps(files, indent=2)
        except Exception as e:
            logger.error(f"Error listing files: {str(e)}")
            # print("Error listing files: ", str(e))
            return f"Error listing files: {str(e)}"

    if tool_name == "read_file":
        try:
            file_path = Path(tool_input["file_path"]).resolve()
            logger.info(f"Reading file: {file_path}")
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                logger.info(f"Successfully read file: {file_path} ({len(content)} characters)")
                return content
        except Exception as e:
            logger.error(f"Error reading file: {str(e)}")
            # print("Error reading file: ", str(e))
            return f"Error reading file: {str(e)}"

    if tool_name == "write_file":
        try:
            file_path = Path(tool_input["file_path"]).resolve()
            logger.info(f"Writing to file: {file_path}")

            # Create directory if it doesn't exist
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(tool_input["content"])

            char_count = len(tool_input["content"])
            logger.info(f"Successfully wrote {char_count} characters to {file_path}")
            return f"Successfully wrote {char_count} characters to {tool_input['file_path']}"
        except Exception as e:
            logger.error(f"Error writing file: {str(e)}")
            return f"Error writing file: {str(e)}"

    return "Unknown tool"

def run_agent(user_message: str, client: anthropic.Anthropic, logger: logging.Logger):
    logger.info("=" * 60)
    # print(f"\n{'=' * 60}")
    logger.info(f"User: {user_message}")
    # print(f"User: {user_message}")
    logger.info("=" * 60)
    # print('=' * 60)

    totalInputToken = 0
    totalOutputToken = 0

    messages = [{"role": "user", "content": user_message}]

    # tk_response = client.messages.count_tokens(
    #         model="qwen-plus",
    #         tools=tools,
    #         messages=messages,
    #     )
        
    # logger.info(f"Input tokens from client count_tokens: {tk_response.json().input_tokens}")

    response = client.messages.create(
        model="qwen-plus",
        max_tokens=8192,
        tools=tools,
        messages=messages,
    )

    totalInputToken+=response.usage.input_tokens
    totalOutputToken+=response.usage.output_tokens
    logger.info(f"Input tokens: {response.usage.input_tokens}")
    logger.info(f"Output tokens: {response.usage.output_tokens}")

    iterations = 0
    tool_calling_count = 0
    max_iterations = 30

    while response.stop_reason == "tool_use" and iterations < max_iterations:
        iterations += 1
        logger.info("Start iteration %d", iterations)

        # Get ALL tool_use blocks (model may request multiple tools at once)
        tool_uses = [block for block in response.content if block.type == "tool_use"]
        logger.info(f"Response content: {response.content}")

        if not tool_uses:
            break
        # Execute all tool calls
        tool_results = []
        tool_names = []
        for tool_use in tool_uses:
            logger.info(f"Agent using tool: {tool_use.name}")
            # print(f"\n🔧 Agent using tool: {tool_use.name}")
            logger.info(f"Input: {tool_use.input}")
            # print(f"   Input: {tool_use.input}")
            
            tool_result = execute_tool(tool_use.name, tool_use.input, logger)
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_use.id,
                "content": tool_result,
            })
            tool_names.append(tool_use.name)
            tool_calling_count+=1
            
        logger.info(f"Tool names: {tool_names}")
        # print("Tool names: ", tool_names)

        # Send back the assistant's response and ALL tool results
        messages.append({"role": "assistant", "content": response.content})
        messages.append({
            "role": "user",
            "content": tool_results,
        })

        # tk_response = client.messages.count_tokens(
        #     model="qwen-plus",
        #     tools=tools,
        #     messages=messages,
        # )
        
        # logger.info(f"Input tokens from client count_tokens: {tk_response.json().input_tokens}")

        response = client.messages.create(
            model="qwen-plus",
            max_tokens=8192,
            tools=tools,
            messages=messages,
        )
    
        totalInputToken+=response.usage.input_tokens
        totalOutputToken+=response.usage.output_tokens
        logger.info(f"Input tokens: {response.usage.input_tokens}")
        logger.info(f"Output tokens: {response.usage.output_tokens}")

    # print("Messages: ", messages)
    final_text = next((block.text for block in response.content if hasattr(block, "text")), None)
    logger.info(f"Agent: {final_text}")
    # print(f"\n✅ Agent: {final_text}\n")
    logger.info(f"Total input tokens: {totalInputToken}")
    # print(f"Total input tokens: {totalInputToken}")
    logger.info(f"Total output tokens: {totalOutputToken}")
    # print(f"Total output tokens: {totalOutputToken}")
    logger.info(f"Total API rounds: {iterations}")
    # print(f"Total API rounds: {iterations}")
    logger.info(f"Total tool calls: {tool_calling_count}")
    # print(f"Total tool calls: {tool_calling_count}")

if __name__ == "__main__":
    load_dotenv()
    # Initialize logger
    logger = setup_logger()
    
    # Initialize Anthropic client
    client = anthropic.Anthropic(
        api_key=os.environ.get("ANTHROPIC_API_KEY"),
        base_url=os.getenv("ANTHROPIC_BASE_URL")
    )
    
    logger.info(f"ANTHROPIC_BASE_URL: {os.environ.get('ANTHROPIC_BASE_URL')}")
    # print(os.environ.get("ANTHROPIC_BASE_URL"))

    message = (
            # CRITICAL INSTRUCTIONS: \
            # 1. First, use list_files to get ALL Python files \
            # 2. Then, you MUST read EVERY SINGLE Python file that was listed - read them ALL before proceeding \
            # 3. Only after reading ALL files, analyze their structure \
            # 4. Finally, create a comprehensive README_byDocumentGenerator.md in the ../WeClone1020 directory\
            # "Generate documentation only for the ../WeClone1020/weclone directory. "
            # "The documentation should be a markdown file and follow the structure below: "
            # "# Project Description "
            # "Brief overview of the project and its purpose"
            # "## Environment Setup "
            # "Setup instructions "
            # "## Architecture "
            # "Main components and their roles "
            # "## API Reference "
            # "Key functions and their signatures "
            # "## Usage Examples "
            # "Code examples showing common patterns "
            # "Read all the files(excluding __init__.py), analyze them and save the README_byDocumentGenerator8.md in the ../WeClone1020 directory "
    )

    message = (
    #         # CRITICAL INSTRUCTIONS: \
    #         # 1. First, use list_files to get ALL Python files \
    #         # 2. Then, you MUST read EVERY SINGLE Python file that was listed - read them ALL before proceeding \
    #         # 3. Only after reading ALL files, analyze their structure \
    #         # 4. Finally, create a comprehensive README_byDocumentGenerator.md in the ../WeClone1020 directory\
            "Generate documentation only for the ../WeClone1020/weclone directory. "
            "The documentation should be a markdown file and follow the structure below: "
            "# Project Description "
            "Brief overview of the project and its purpose"
            "## Environment Setup "
            "Setup instructions "
            "## Architecture "
            "Main components and their roles "
            "## API Reference "
            "Key functions and their signatures "
            "## Usage Examples "
            "Code examples showing common patterns "
            "Read all the files(excluding __init__.py) in the specified directry above, analyze them. Finally, save the README_byDocumentGenerator6.md in the ../WeClone1020 directory "  #prompt matters, the last 'in the specified directory above' here can help agent avoid listing files outside of the target directory
    )
    
    # Run the agent
    run_agent(
        user_message=message,
        client=client,
        logger=logger
    )