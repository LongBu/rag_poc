variable "subscription_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.subscription_id))
    error_message = "Supply the selected subscription UUID."
  }
}
variable "tenant_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.tenant_id))
    error_message = "Supply the selected Entra tenant UUID."
  }
}
variable "name" {
  type    = string
  default = "private-azure-chat"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,30}[a-z0-9]$", var.name)) && !strcontains(var.name, "--")
    error_message = "Use 3-32 lowercase letters, digits or single hyphens, starting with a letter and ending with a letter or digit."
  }
}
variable "location" {
  type    = string
  default = "eastus2"
  validation {
    condition     = contains(["eastus2", "eastus", "westus3", "centralus", "southcentralus", "northcentralus", "westus", "westus2"], var.location)
    error_message = "Choose an explicitly verified US resource region."
  }
}
variable "resource_group_name" {
  type        = string
  description = "Existing model-root resource group; never recreated by this root."
  validation {
    condition     = can(regex("^[a-zA-Z0-9_.()-]{1,90}$", var.resource_group_name)) && !endswith(var.resource_group_name, ".")
    error_message = "Supply the model root resource_group_name."
  }
}
variable "ingestion_object_id" {
  type        = string
  description = "Developer user identity for explicit index administration and upload."
  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$", var.ingestion_object_id))
    error_message = "Supply the ingestion developer object UUID."
  }
}
