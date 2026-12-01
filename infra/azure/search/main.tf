resource "azurerm_search_service" "corpus" {
  name                          = "${var.name}-search"
  resource_group_name           = var.resource_group_name
  location                      = var.location
  sku                           = "free"
  local_authentication_enabled  = false
  public_network_access_enabled = true
  tags                          = { Project = var.name }
}
resource "azurerm_role_assignment" "ingestion" {
  for_each             = toset(["Search Service Contributor", "Search Index Data Contributor"])
  scope                = azurerm_search_service.corpus.id
  role_definition_name = each.value
  principal_id         = var.ingestion_object_id
  principal_type       = "User"
}
