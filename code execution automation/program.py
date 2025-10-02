import yaml
import sys

def yaml_load(filename):
    """
    Load and parse a YAML file.
    
    Args:
        filename: Path to the YAML file to load
        
    Returns:
        The parsed YAML content as a Python data structure
    """
    try:
        with open(filename, 'r') as file:
            data = yaml.safe_load(file)
            return data
    except FileNotFoundError:
        print(f"Error: File '{filename}' not found.")
        return None
    except yaml.YAMLError as e:
        print(f"Error parsing YAML: {e}")
        return None
    except Exception as e:
        print(f"An error occurred: {e}")
        return None

def main():
    # Check if filename is provided as command line argument
    if len(sys.argv) != 2:
        print("Usage: python script.py <yaml_filename>")
        sys.exit(1)
    
    filename = sys.argv[1]
    
    # Load the YAML file
    result = yaml_load(filename)
    
    # Display the result
    if result is not None:
        print(f"Parsed YAML content from {filename}:")
        print(result)
    else:
        if result is None:
            print(f"Result: {result} (empty or error)")

if __name__ == "__main__":
    main()